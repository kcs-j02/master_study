#include "embedding.cuh"

int main(int argc,char** argv){
  if(argc!=2 && argc!=9) return 1;
  int gc=atoi(argv[1]);
  auto res=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(2,114);
  {
    Table a(res.streams[0],256,47),b(res.streams[1],256,72927344);
    cudaEvent_t start,doneA,doneB;
    for(auto p:{&start,&doneA,&doneB}) CUDA_CHECK(cudaEventCreate(p));
    auto run=[&](int mb,int mb2,int len,int len2,int blocks,int first,int reps){
      if(mb<=0||mb>256||mb2<=0||mb2>256||len<8||len>max_length||len%8||len2<8||len2>max_length||len2%8||blocks<=0||reps<0) throw std::runtime_error("shape");
      a.prepare(mb,len); b.prepare(mb2,len2);
      CUDA_CHECK(cudaDeviceSynchronize());
      auto launch=[&](){
        if(first) b.launch(blocks);
        a.launch(blocks);
        if(!first) b.launch(blocks);
      };
      launch();
      CUDA_CHECK(cudaDeviceSynchronize());
      if(!reps) CUDA_CHECK(cudaProfilerStart());
      for(int r=0;r<std::max(1,reps);r++){
        CUDA_CHECK(cudaEventRecord(start,a.stream));
        CUDA_CHECK(cudaStreamWaitEvent(b.stream,start,0));
        launch();
        CUDA_CHECK(cudaEventRecord(doneA,a.stream));
        CUDA_CHECK(cudaEventRecord(doneB,b.stream));
        CUDA_CHECK(cudaDeviceSynchronize());
        if(!reps) CUDA_CHECK(cudaProfilerStop());
        float t1,t2;
        CUDA_CHECK(cudaEventElapsedTime(&t1,start,doneA));
        CUDA_CHECK(cudaEventElapsedTime(&t2,start,doneB));
        printf("%d,%d,%d,%d,%d,%d,%d,%d,%.6f,%.6f,%.6f\n",gc,mb,mb2,len,len2,blocks,first,r,t1,t2,std::max(t1,t2));
      }
    };
    if(argc==9) {
      run(atoi(argv[2]),atoi(argv[3]),atoi(argv[4]),atoi(argv[5]),atoi(argv[6]),atoi(argv[7]),atoi(argv[8]));
      a.verify(); b.verify();
    } else {
#ifdef LONG_HISTORY
      for(int mb:{12,24,32,40,48,64}) for(int mb2:{24,40,256}) for(int length:{64,128,256,512,1024})
        for(int first:{0,1}) run(mb,mb2,length,length,bags/8,first,6);
#else
      for(int mb:{12,24,32,40,48,64}) for(int mb2:{24,40,256}) for(int len2:{8,32,64})
        for(int blocks:{256,512,8192}) for(int first:{0,1}) run(mb,mb2,64,len2,blocks,first,4);
#endif
    }
    for(auto p:{start,doneA,doneB}) CUDA_CHECK(cudaEventDestroy(p));
  }
  destroy_runtime_resources(res);
}
