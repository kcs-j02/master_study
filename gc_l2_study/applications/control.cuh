// Matched follow-up for applications that can merge all chains into one batch.
template<class First,class Second,class Reset,class Verify>
void compare_batch(std::string job,const Rows& rows,int active,int bytes,First first,Second second,Reset reset,Verify verify){
    CUdevice dev; CUdevResource full{}; cudaDeviceProp prop;
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    OK(cudaGetDeviceProperties(&prop,0));
    int total=full.sm.smCount,unit=full.sm.smCoscheduledAlignment,n=rows.size();
    auto plan=cacheplan::choose(rows,total,unit,active,bytes,prop.l2CacheSize).at("proposed");
    auto sm=plan.sm;
    int k=sm.size(), idle=total-std::accumulate(sm.begin(),sm.end(),0);
    if(idle)sm.push_back(idle);
    Streams split(dev,full,sm,true),shared(dev,full,Rows(k,0),false);
    std::vector<std::string> labels={"batch","off","proposed"};
    cudaEvent_t start,stop,join[5];
    OK(cudaEventCreate(&start));OK(cudaEventCreate(&stop));
    for(auto& e:join)OK(cudaEventCreateWithFlags(&e,cudaEventDisableTiming));
    auto measure=[&](int which){
        auto& s=which==2?split.stream:shared.stream;
        OK(cudaEventRecord(start,s[0]));
        if(which==0){
            first(0,256,s[0]);second(0,256,s[0]);
        }else{
            for(int j=1;j<k;++j)OK(cudaStreamWaitEvent(s[j],start));
            Rows waiting(k);
            for(int d=0;d<n;++d)for(int phase=0;phase<2;++phase){
                std::fill(waiting.begin(),waiting.end(),0);
                int off=0;
                for(int i=0;i<n;++i){
                    int j=plan.lane[i];
                    if(waiting[j]++==d){
                        if(phase==0)first(off,rows[i],s[j]);else second(off,rows[i],s[j]);
                    }
                    off+=rows[i];
                }
            }
            for(int j=1;j<k;++j){OK(cudaEventRecord(join[j],s[j]));OK(cudaStreamWaitEvent(s[0],join[j]));}
        }
        OK(cudaEventRecord(stop,s[0]));OK(cudaEventSynchronize(stop));OK(cudaGetLastError());
        float t;OK(cudaEventElapsedTime(&t,start,stop));return t;
    };
    Rows ids={0,1,2};
    for(int id:ids){reset();OK(cudaDeviceSynchronize());measure(id);verify();}
    std::mt19937 engine(25187);
    std::cout.precision(9);
    for(int trial=-10;trial<101;++trial){
        std::shuffle(ids.begin(),ids.end(),engine);
        for(int id:ids){
            float ms=measure(id);
            if(trial>=0)std::cout<<job<<','<<trial<<','<<labels[id]<<','<<ms<<'\n';
        }
    }
    for(auto& e:join)OK(cudaEventDestroy(e));
    OK(cudaEventDestroy(stop));OK(cudaEventDestroy(start));
}
