    if(!blur||tasks.size()!=96)return 4;
    auto &f=images.back();
    int w=f.h,h=f.w;
    int maxcta;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&maxcta,d_transpose,256,0));
    cudaFuncAttributes attr{};
    OK(cudaFuncGetAttributes(&attr,d_transpose));
    fprintf(stderr,"w=%d,h=%d,maxcta=%d,regs=%d,shared=%zu\n",w,h,maxcta,attr.numRegs,attr.sharedSizeBytes);
    std::vector<std::unique_ptr<AuxiliaryGC>> pools;
    struct Test{int sm,div;cudaStream_t st;};
    std::vector<Test> tests;
    // Retain the exact input and output buffers of the last transpose in stream 3.
    for(auto &t:tasks)t.submit(0);
    OK(cudaDeviceSynchronize());
    verify();
    auto launch=[&](Test x){
        if(x.div==1) tasks[95].submit(x.st);
        else d_transpose<<<dim3(w/16,h/16/x.div),dim3(16,16),0,x.st>>>(
            (uint*)f.output,(uint*)f.tmp,w,h);
    };
    for(int sm:{0,32,48,56,80,96,114}){
        fprintf(stderr,"width %d\n",sm);
        pools.emplace_back(new AuxiliaryGC(5));
        pools.back()->create(sm?std::vector<int>{sm}:std::vector<int>{});
        auto st=pools.back()->stream(3);
        for(int div:{1,2,4,8}){
            if(h%(div*16))return 5;
            Test x{sm,div,st};
            OK(cudaMemsetAsync(f.output,0xff,w*h*4,st));
            launch(x);
            OK(cudaStreamSynchronize(st));
            std::vector<unsigned char> a(w*h*4);
            OK(cudaMemcpy(a.data(),f.output,a.size(),cudaMemcpyDeviceToHost));
            for(int j=0;j<w;j++){
                if(memcmp(a.data()+j*h*4,f.ref.data()+j*h*4,(h/div)*4))return 6;
                for(int k=h/div*4;k<h*4;k++)if(a[j*h*4+k]!=255)return 7;
            }
            if(mode=="trace"||mode=="map"||div==1||((sm==56||sm==48) && div==2))tests.push_back(x);
        }
    }
    fprintf(stderr,"verified all 28 configurations\n");
    std::mt19937 gen(18752);
    if(mode=="map"){
        unsigned *ids;
        OK(cudaMalloc(&ids,1536*sizeof(unsigned)));
        std::vector<unsigned> smids(1536);
        for(int rep=0;rep<16;rep++){
            std::shuffle(tests.begin(),tests.end(),gen);
            for(auto x:tests){
                int n=1536/x.div;
                mapped_transpose<<<dim3(w/16,h/16/x.div),dim3(16,16),0,x.st>>>(ids,
                    (uint*)f.output,(uint*)f.tmp,w,h);
                OK(cudaStreamSynchronize(x.st));
                OK(cudaMemcpy(smids.data(),ids,n*sizeof(unsigned),cudaMemcpyDeviceToHost));
                std::map<unsigned,int> counts;
                for(int j=0;j<n;j++)counts[smids[j]]++;
                for(auto [id,c]:counts)printf("%d,%d,%d,%u,%d\n",rep,x.sm,n,id,c);
            }
        }
        OK(cudaFree(ids));
    }else if(mode=="trace"){
        FILE* order=fopen("/tmp/ga_order.csv","w");
        if(!order)return 9;
        for(int i=0;i<1000;i++)launch(tests.front());
        OK(cudaDeviceSynchronize());
        OK(cudaProfilerStart());
        for(int r=0;r<201;r++){
            std::shuffle(tests.begin(),tests.end(),gen);
            for(auto x:tests){
                launch(x);
                OK(cudaStreamSynchronize(x.st));
                fprintf(order,"case,%d,%d,%d\n",r,x.sm,1536/x.div);
            }
        }
        OK(cudaProfilerStop());
        fclose(order);
    }else{
        for(int r=0;r<3;r++){
            std::shuffle(tests.begin(),tests.end(),gen);
            for(auto x:tests){
                for(int i=0;i<48;i++)launch(x);
                OK(cudaStreamSynchronize(x.st));
                OK(cudaProfilerStart());
                for(int i=0;i<128;i++)launch(x);
                OK(cudaStreamSynchronize(x.st));
                OK(cudaProfilerStop());
                printf("case,%d,%d,%d\n",r,x.sm,1536/x.div);
                fflush(stdout);
            }
        }
    }
