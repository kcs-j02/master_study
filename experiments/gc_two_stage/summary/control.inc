    using namespace stage;
    if(mode!="time" || rows!=Rows{224,32})return 8;
    Graph g; for(auto &u:tasks)g.push_back(u.pred);
    Structure graph(g);
    auto z=graph.make("proposed",{0,0});
    if(graph.key(z)!="0.0/1.1/2.0/3.1/")return 9;
    std::vector<std::unique_ptr<Exec>> runs;
    for(int sm:{0,56}){
        auto alt=z; std::swap(alt[0],alt[1]);
        for(int rev:{0,1}){
            runs.emplace_back(new Exec(std::string(rev?"small":"large")+std::to_string(sm),rev?alt:z,tasks,2,sm));
            reset(); OK(cudaDeviceSynchronize()); runs.back()->run(); verify();
            std::cerr<<"verified,"<<job<<","<<runs.back()->name<<std::endl;
        }
    }
    std::mt19937 rng(std::stoul(std::getenv("ORDER_SEED")));
    std::cout<<std::setprecision(10);
    for(int i=-15;i<151;i++){
        std::shuffle(runs.begin(),runs.end(),rng);
        for(auto &r:runs){
            auto ms=r->run();
            if(i>=0)std::cout<<job<<','<<r->name<<','<<i<<','<<ms<<'\n';
        }
    }
