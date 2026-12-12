#include "driver.cuh"

int main(int argc,char** argv) try {
  if(argc!=3 && argc!=7) throw std::invalid_argument("driver pair|dag rank|id|serial [blocks gc_sm seed repetitions]");
  Plan plan(argv[1],argv[2]);
  if(argc==3){plan.print(); return 0;}
  int blocks=std::stoi(argv[3]), gc=std::stoi(argv[4]), reps=std::stoi(argv[6]);
  unsigned seed=std::stoul(argv[5]);
  const int streams=plan.decision.schedule.stream_count;
  if(blocks<1 || blocks>bags/8 || gc<0 || gc>104 || gc%8 || (streams==1 && gc) || reps<1)
    throw std::invalid_argument("invalid execution parameters");
  auto resources=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(streams,114);
  {
    auto& s=resources.streams;
    Table a(s.at(plan.stream(plan.a)),256,47+seed);
    Table b(s.at(plan.stream(plan.b)),256,72927344+seed);
    a.prepare(24,64); b.prepare(40,64);
    float *score=nullptr;
    if(plan.extended) CUDA_CHECK(cudaMalloc(&score,bags*sizeof(float)));
    std::array<cudaEvent_t,4> done{};
    cudaEvent_t start;
    CUDA_CHECK(cudaEventCreate(&start));
    for(auto& e:done) CUDA_CHECK(cudaEventCreate(&e));
    auto op=[&](int id,cudaStream_t stream){
      if(id==plan.a || id==plan.b) {
        auto& t=id==plan.a?a:b;
        bag_sum<<<blocks,256,0,stream>>>(t.table,t.ids,t.out,bags,t.length);
      } else if(id==2) {
        rectify<<<bags/2,256,0,stream>>>((float*)a.out,bags*128);
      } else {
        dot_product<<<bags/8,256,0,stream>>>((float*)a.out,(float*)b.out,score);
      }
    };
    auto run=[&](){
      CUDA_CHECK(cudaEventRecord(start,s[0]));
      for(int i=1;i<streams;i++) CUDA_CHECK(cudaStreamWaitEvent(s[i],start,0));
      for(int id:plan.trace.order){
        auto stream=s[plan.stream(id)];
        for(int pred:plan.tasks[id].preds)
          if(plan.stream(id)!=plan.stream(pred)) CUDA_CHECK(cudaStreamWaitEvent(stream,done[pred],0));
        op(id,stream);
        CUDA_CHECK(cudaEventRecord(done[id],stream));
      }
      CUDA_CHECK(cudaDeviceSynchronize());
      float total=0;
      for(int id:plan.trace.order){
        float t=0;
        CUDA_CHECK(cudaEventElapsedTime(&t,start,done[id]));
        total=std::max(total,t);
      }
      return total;
    };
    CUDA_CHECK(cudaDeviceSynchronize());
    for(int i=0;i<3;i++) run();
    std::vector<float> times(reps);
    for(auto& t:times) t=run();
    // Compare all output bits with the same operations in a single stream.
    const size_t count=plan.extended?bags:bags*128;
    auto snapshot=[&](){
      std::vector<float> host(count*(plan.extended?1:2));
      CUDA_CHECK(cudaMemcpy(host.data(),plan.extended?score:(float*)a.out,count*sizeof(float),cudaMemcpyDeviceToHost));
      if(!plan.extended) CUDA_CHECK(cudaMemcpy(host.data()+count,b.out,count*sizeof(float),cudaMemcpyDeviceToHost));
      return host;
    };
    auto actual=snapshot();
    for(int id:plan.trace.order) op(id,s[0]);
    CUDA_CHECK(cudaDeviceSynchronize());
    auto reference=snapshot();
    if(std::memcmp(actual.data(),reference.data(),actual.size()*sizeof(float))) throw std::runtime_error("serial mismatch");
    std::cout<<"verified_ms"<<std::setprecision(10);
    for(float t:times) std::cout<<","<<t;
    std::cout<<"\n";
    CUDA_CHECK(cudaEventDestroy(start));
    for(auto e:done) CUDA_CHECK(cudaEventDestroy(e));
    if(score) CUDA_CHECK(cudaFree(score));
  }
  destroy_runtime_resources(resources);
  return 0;
} catch(const std::exception& e){ std::cerr<<e.what()<<"\n";return 1; }
