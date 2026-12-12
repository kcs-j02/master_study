// Two branches of normalized cross correlation. No performance data in the plan.
#include "ncc_common.cuh"

int main(int argc,char **argv) {
    if (argc!=3) return 4;
    int n=atoi(argv[1]);
    if (n<4096 || n>65536 || n%4096!=0) return 4;
    std::string mode=argv[2];
    const bool branches=mode=="branches";
    OK(cudaSetDevice(0));
    CUdevice dev;
    OK(cuDeviceGet(&dev,0));
    CUdevResource full{};
    OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    cudaDeviceProp prop;
    OK(cudaGetDeviceProperties(&prop,0));
    int active;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&active,correlations,threads,0));
    fprintf(stderr,"%s, L2=%d bytes, SM=%d, max dot blocks/SM=%d\n",
            prop.name,prop.l2CacheSize,full.sm.smCount,active);
    std::array<Plan,5> plan{{{"serial",0},{"shared",1},{"equal",2},{"depth",3},{"reverse",4}}};
    std::vector<int> ids;
    for (auto &p: plan) if (mode=="time" || branches || mode==p.name) {
        p.init(dev,full);
        ids.push_back(p.kind);
        fprintf(stderr,"%s %u/%u\n",p.name,p.sm[0],p.sm[1]);
    }
    if (ids.empty()) return 4;
    float *x=allocate(tiles*n), *w=allocate(templates*n), *dots=allocate(outputs),
          *mu=allocate(tiles), *ss=allocate(tiles), *inv=allocate(tiles), *out=allocate(outputs);
    prepare<<<tiles*n/threads,threads>>>(x,tiles*n);
    // Synthetic zero-mean unit-norm templates (balanced signs).
    std::mt19937 rng(314159);
    std::vector<float> weights(n*templates);
    for (int k=0;k<templates;k++) {
        auto start=weights.begin()+k*n;
        for (int i=0;i<n;i++) start[i]=(i<n/2?1.f:-1.f)/sqrtf(float(n));
        std::shuffle(start,start+n,rng);
    }
    OK(cudaMemcpy(w,weights.data(),weights.size()*sizeof(float),cudaMemcpyHostToDevice));
    OK(cudaDeviceSynchronize());
    cudaEvent_t start,done,end;
    OK(cudaEventCreate(&start));
    OK(cudaEventCreateWithFlags(&done,branches ? cudaEventDefault : cudaEventDisableTiming));
    OK(cudaEventCreate(&end));
    cudaEvent_t stats_done{};
    if (branches) OK(cudaEventCreate(&stats_done));
    float dot_ms=0, stats_ms=0;
    auto run=[&](int id) {
        const Plan &p=plan[id];
        OK(cudaEventRecord(start,p.b));
        if (id) OK(cudaStreamWaitEvent(p.a,start));
        correlations<<<tiles,threads,0,p.a>>>(x,w,dots,n);
        if (id) OK(cudaEventRecord(done,p.a));
        stats<false><<<tiles,threads,0,p.b>>>(x,nullptr,mu,n);
        stats<true><<<tiles,threads,0,p.b>>>(x,mu,ss,n);
        inverse<<<tiles/threads,threads,0,p.b>>>(ss,inv);
        if (branches && id) OK(cudaEventRecord(stats_done,p.b));
        if (id) OK(cudaStreamWaitEvent(p.b,done));
        normalize<<<outputs/threads,threads,0,p.b>>>(dots,inv,out);
        OK(cudaEventRecord(end,p.b)); OK(cudaEventSynchronize(end));
        OK(cudaGetLastError());
        float ms;
        OK(cudaEventElapsedTime(&ms,start,end));
        if (branches && id) {
            OK(cudaEventElapsedTime(&dot_ms,start,done));
            OK(cudaEventElapsedTime(&stats_ms,start,stats_done));
        }
        return ms;
    };
    if (mode=="time" || branches) {
        std::vector<float> reference, result(outputs);
        for (int id:ids) {
            OK(cudaMemset(out,0xff,outputs*sizeof(float)));
            OK(cudaDeviceSynchronize());
            run(id);
            OK(cudaMemcpy(result.data(),out,outputs*sizeof(float),cudaMemcpyDeviceToHost));
            if (!id) reference=result;
            if (result!=reference) {fprintf(stderr,"incorrect %s\n",plan[id].name); return 6;}
        }
        // Double precision CPU reference for the first image, all templates.
        std::vector<float> host(n);
        OK(cudaMemcpy(host.data(),x,n*sizeof(float),cudaMemcpyDeviceToHost));
        double sum=0, sq=0;
        for (double v:host) {sum+=v; sq+=v*v;}
        for (int k=0;k<templates;k++) {
            double dot=0;
            for (int j=0;j<n;j++) dot+=(double(host[j])-sum/n)*weights[k*n+j];
            if (fabs(dot/sqrt(sq-sum*sum/n)-reference[k])>1e-5) return 7;
        }
        fprintf(stderr,"all outputs match serial, CPU sample passed\n");
        if (branches) {
            // Both elapsed times share the DAG start. Exclude the serial reference.
            ids.erase(std::remove(ids.begin(),ids.end(),0),ids.end());
            puts("pixels,trial,plan,sm_dot,sm_stats,ms,dot_end_ms,stats_end_ms,dot_only_ms");
        } else puts("pixels,trial,plan,sm_dot,sm_stats,ms");
        for (int t=-10;t<101;t++) {
            std::shuffle(ids.begin(),ids.end(),rng);
            for (int id:ids) {
                float ms=run(id);
                float solo=0;
                if (branches) {
                    // Matched control: same SM allocation, no concurrent statistics.
                    auto s=plan[id].a;
                    OK(cudaEventRecord(start,s));
                    correlations<<<tiles,threads,0,s>>>(x,w,dots,n);
                    OK(cudaEventRecord(end,s));
                    OK(cudaEventSynchronize(end));
                    OK(cudaGetLastError());
                    OK(cudaEventElapsedTime(&solo,start,end));
                }
                if (t>=0) {
                    printf("%d,%d,%s,%u,%u,%.8f",n,t,plan[id].name,plan[id].sm[0],plan[id].sm[1],ms);
                    if (branches) printf(",%.8f,%.8f,%.8f",dot_ms,stats_ms,solo);
                    putchar('\n');
                }
            }
        }
    } else {
        for (int i=0;i<10;i++) run(ids[0]);
        OK(cudaProfilerStart());
        run(ids[0]);
        OK(cudaProfilerStop());
    }
    for (auto evt:{start,done,end}) OK(cudaEventDestroy(evt));
    if (branches) OK(cudaEventDestroy(stats_done));
    for (auto ptr:{x,w,dots,mu,ss,inv,out}) OK(cudaFree(ptr));
    for (int id:ids) plan[id].close();
}
