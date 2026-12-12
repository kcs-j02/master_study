#include "../ncc_common.cuh"
#include "scheduler.hpp"
#include <fstream>
using namespace dag;
constexpr int side=128, pixels=side*side, batches=8;
constexpr int size_all=tiles*pixels, batch=size_all/batches;
static_assert(tiles%batches==0 && batch%threads==0);

// Separable binomial blur followed by unsharp masking on independent images.
template<int stride>
__global__ void smooth(const float *src,float *dst) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    int j=(i/stride)%side;
    float l=src[i-(j>0 ? stride : 0)], r=src[i+(j+1<side ? stride : 0)];
    dst[i]=.25f*(l+2.f*src[i]+r);
}
__global__ void sharpen(const float *x,const float *blur,float *dst) {
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    dst[i]=fminf(1.f,fmaxf(0.f,x[i]+.5f*(x[i]-blur[i])));
}

Graph graph(bool filter,bool ncc) {
    Graph g;
    if (filter) {
        g.resize(3*batches);
        for (int i=batches;i<3*batches;i++) g[i]={i-batches};
    }
    if (ncc) {
        std::vector<int> feeds;
        if (filter) for (int i=2*batches;i<3*batches;i++) feeds.push_back(i);
        int base=g.size();
        // Mean, dot products, centered sum of squares, inverse norm, join.
        g.push_back(feeds); g.push_back(feeds);
        g.push_back({base}); g.push_back({base+2}); g.push_back({base+1,base+3});
    }
    return g;
}
struct Run {
    std::string name;
    Plan *pool;
    Schedule steps;
    std::vector<std::vector<int>> waits;
    std::vector<bool> record;
    int adjacent=0, sync=0;
    Run(std::string label,Plan &p,const Graph &g,bool use_edges)
        :name(label),pool(&p),steps(schedule(g,p.kind?2:1,use_edges)),waits(g.size()),record(g.size()) {
        std::vector<int> stream(g.size(),-1),slot(g.size(),-1);
        for (auto [v,s,t]:steps) {
            for (int u:g[v]) {
                if (stream[u]<0 || slot[u]>=t) throw std::logic_error("invalid schedule");
                if (s!=stream[u]) { waits[v].push_back(u); record[u]=true; sync++; }
                else if (slot[u]+1==t) adjacent++;
            }
            stream[v]=s;
            slot[v]=t;
        }
    }
};
int main(int argc,char **argv) {
    if (argc!=3) return 4;
    std::string job=argv[1],mode=argv[2];
    if (job!="ncc" && job!="filter" && job!="order" && job!="pipeline") return 4;
    const bool filter=job!="ncc", ncc=job=="ncc" || job=="pipeline", order=job=="order";
    auto g=graph(filter,ncc);
    OK(cudaSetDevice(0));
    CUdevice dev;
    OK(cuDeviceGet(&dev,0));
    CUdevResource full{};
    OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    Plan serial{"serial",0},shared{"shared",1},equal{"equal",2};
    for (auto p:{&serial,&shared,&equal}) p->init(dev,full);
    std::vector<Run> runs;
    runs.emplace_back("serial",serial,g,false);
    runs.emplace_back("height_shared",shared,g,false);
    runs.emplace_back("edge_shared",shared,g,true);
    runs.emplace_back("height_gc",equal,g,false);
    runs.emplace_back("edge_gc",equal,g,true);
    if (mode=="time") {
        std::ofstream plans("plan_"+job+".csv");
        plans<<"policy,slot,stream,task,parents,wait_for\n";
        for (auto &r:runs) {
            for (auto [v,s,t]:r.steps) {
                plans<<r.name<<','<<t<<','<<s<<','<<v<<',';
                for (int u:g[v]) plans<<u<<' ';
                plans<<',';
                for (int u:r.waits[v]) plans<<u<<' ';
                plans<<'\n';
            }
        }
    }
    auto data=[](int n) {
        auto x=allocate(n);
        prepare<<<(n+threads-1)/threads,threads>>>(x,n);
        return x;
    };
    float *x=data(size_all), *h=allocate(size_all), *v=allocate(size_all), *sharp=allocate(size_all);
    float *aux=order?data(2*size_all):nullptr, *w=allocate(templates*pixels);
    float *dot=allocate(outputs),*mu=allocate(tiles),*ss=allocate(tiles),*inv=allocate(tiles),*out=allocate(outputs);
    std::mt19937 rng(314159);
    std::vector<float> weights(pixels*templates);
    for (int k=0;k<templates;k++) {
        auto start=weights.begin()+k*pixels;
        for (int i=0;i<pixels;i++) start[i]=(i<pixels/2?1.f:-1.f)/sqrtf(float(pixels));
        std::shuffle(start,start+pixels,rng);
    }
    OK(cudaMemcpy(w,weights.data(),weights.size()*sizeof(float),cudaMemcpyHostToDevice));
    OK(cudaDeviceSynchronize());
    auto launch=[&](int task,cudaStream_t s) {
        if (filter && task<3*batches) {
            int offset=(task%batches)*batch;
            if (task<batches)
                smooth<1><<<batch/threads,threads,0,s>>>(x+offset,h+offset);
            else if (task<2*batches)
                smooth<side><<<batch/threads,threads,0,s>>>((order?aux:h)+offset,v+offset);
            else
                sharpen<<<batch/threads,threads,0,s>>>(x+offset,(order?aux+size_all:v)+offset,sharp+offset);
            return;
        }
        const float *image=filter?sharp:x;
        switch(task-(filter?3*batches:0)) {
        case 0: stats<false><<<tiles,threads,0,s>>>(image,nullptr,mu,pixels); break;
        case 1: correlations<<<tiles,threads,0,s>>>(image,w,dot,pixels); break;
        case 2: stats<true><<<tiles,threads,0,s>>>(image,mu,ss,pixels); break;
        case 3: inverse<<<tiles/threads,threads,0,s>>>(ss,inv); break;
        case 4: normalize<<<outputs/threads,threads,0,s>>>(dot,inv,out); break;
        default: throw std::logic_error("invalid kernel");
        }
    };
    std::vector<cudaEvent_t> events(g.size());
    for (auto &e:events) OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    cudaEvent_t start,end,other;
    OK(cudaEventCreate(&start)); OK(cudaEventCreate(&end));
    OK(cudaEventCreateWithFlags(&other,cudaEventDisableTiming));
    auto execute=[&](const Run &r) {
        // Stream 0 receives the longer statistics chain, stream 1 the dot products.
        cudaStream_t streams[]={r.pool->b,r.pool->a};
        OK(cudaEventRecord(start,streams[0]));
        if (r.pool->kind) OK(cudaStreamWaitEvent(streams[1],start));
        for (const auto &step:r.steps) {
            int task=step.task;
            auto s=streams[step.stream];
            for (int u:r.waits[task]) OK(cudaStreamWaitEvent(s,events[u]));
            launch(task,s);
            if (r.record[task]) OK(cudaEventRecord(events[task],s));
        }
        if (r.pool->kind) {
            OK(cudaEventRecord(other,streams[1]));
            OK(cudaStreamWaitEvent(streams[0],other));
        }
        OK(cudaEventRecord(end,streams[0])); OK(cudaEventSynchronize(end));
        OK(cudaGetLastError());
        float ms;
        OK(cudaEventElapsedTime(&ms,start,end));
        return ms;
    };
    if (mode=="time") {
        std::vector<std::pair<float*,int>> buffers;
        if (filter) for (auto ptr:{h,v,sharp}) buffers.emplace_back(ptr,size_all);
        if (ncc) buffers.emplace_back(out,outputs);
        std::vector<std::vector<float>> reference;
        for (const auto &r:runs) {
            for (auto [ptr,n]:buffers) OK(cudaMemset(ptr,0xff,n*sizeof(float)));
            OK(cudaDeviceSynchronize());
            execute(r);
            for (size_t j=0;j<buffers.size();++j) {
                auto [ptr,n]=buffers[j];
                std::vector<float> values(n);
                OK(cudaMemcpy(values.data(),ptr,n*sizeof(float),cudaMemcpyDeviceToHost));
                if (!r.pool->kind) reference.emplace_back(std::move(values));
                else if (values!=reference.at(j)) {fprintf(stderr,"mismatch %s\n",r.name.c_str()); return 6;}
            }
        }
        fprintf(stderr,"%s: all outputs match serial, streams 0/1 on %u/%u SM\n",
                job.c_str(),equal.sm[1],equal.sm[0]);
        std::vector<int> ids={0,1,2,3,4};
        puts("job,policy,trial,ms,adjacent,edges,sync,sm0,sm1");
        int edges=0;
        for (const auto &p:g) edges+=p.size();
        for (int t=-10;t<101;++t) {
            std::shuffle(ids.begin(),ids.end(),rng);
            for (int i:ids) {
                const auto &r=runs[i];
                float ms=execute(r);
                if (t>=0) printf("%s,%s,%d,%.8f,%d,%d,%d,%u,%u\n",job.c_str(),r.name.c_str(),t,ms,
                                r.adjacent,edges,r.sync,r.pool->sm[1],r.pool->sm[0]);
            }
        }
    } else {
        auto it=std::find_if(runs.begin(),runs.end(),[&](auto &r){return r.name==mode;});
        if (it==runs.end()) return 5;
        for (int i=0;i<10;i++) execute(*it);
        OK(cudaProfilerStart()); execute(*it); OK(cudaProfilerStop());
    }
    for (auto e:events) OK(cudaEventDestroy(e));
    for (auto e:{start,end,other}) OK(cudaEventDestroy(e));
    for (auto ptr:{x,h,v,sharp,aux,w,dot,mu,ss,inv,out}) if (ptr) OK(cudaFree(ptr));
    for (auto p:{&serial,&shared,&equal}) p->close();
}
