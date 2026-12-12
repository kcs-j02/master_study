// Additional controls for the fixed 2-chain DAG. No feedback to scheduling.
void controls(std::string job, std::string mode, const std::vector<Task> &tasks,
              std::function<void(cudaStream_t)> whole, std::function<void()> verify,
              std::function<void()> reset) {
    if(tasks.size()!=4)throw std::invalid_argument("expected two chains");
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    std::vector<std::unique_ptr<Streams>> pool;
    std::vector<std::string> labels;
    auto add=[&](std::string name,Split sm,bool gc){
        if(mode!="time" && mode!=name)return;
        labels.push_back(name);
        pool.emplace_back(new Streams(dev,full,sm,gc));
    };
    add("whole",{114},false);
    add("one",{114},false);
    add("shared2",{114,114},false);
    for(int a:{24,40,58,72,88,104}) add("sm"+std::to_string(a),{a,114-a},true);
    if(pool.empty())throw std::invalid_argument("policy");
    cudaEvent_t begin,end,done;
    OK(cudaEventCreate(&begin));OK(cudaEventCreate(&end));
    OK(cudaEventCreateWithFlags(&done,cudaEventDisableTiming));
    auto run=[&](int k){
        auto &s=pool[k]->stream;
        OK(cudaEventRecord(begin,s[0]));
        if(labels[k]=="whole")whole(s[0]);
        else if(labels[k]=="one"){
            for(int i:{0,2,1,3}) tasks[i].submit(s[0]);
        }else{
            OK(cudaStreamWaitEvent(s[1],begin));
            for(int i:{0,1,2,3})tasks[i].submit(s[i%2]);
            OK(cudaEventRecord(done,s[1]));OK(cudaStreamWaitEvent(s[0],done));
        }
        OK(cudaEventRecord(end,s[0]));OK(cudaEventSynchronize(end));OK(cudaGetLastError());
        float ms;OK(cudaEventElapsedTime(&ms,begin,end));return ms;
    };
    if(mode=="time"){
        std::vector<int> ids;
        for(int k=0;k<int(labels.size());k++){
            reset(); OK(cudaDeviceSynchronize());run(k);verify();
            std::cerr<<labels[k]<<" verified\n";ids.push_back(k);
        }
        std::mt19937 rng(142857);
        std::ofstream f("controls_"+job+".csv");
        f<<"job,policy,trial,ms\n";f.precision(9);
        for(int t=-10;t<101;t++){
            std::shuffle(ids.begin(),ids.end(),rng);
            for(int k:ids){
                auto ms=run(k);
                if(t>=0)f<<job<<','<<labels[k]<<','<<t<<','<<ms<<'\n';
            }
        }
    }else{
        for(int i=0;i<10;i++)run(0);
        OK(cudaProfilerStart());run(0);OK(cudaProfilerStop());
    }
    OK(cudaEventDestroy(begin));OK(cudaEventDestroy(end));OK(cudaEventDestroy(done));
}
