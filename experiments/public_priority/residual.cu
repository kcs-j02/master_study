// Algorithmic control: compute M^T (Mx - b) with two matrix passes.
#include "numeric_ops.cuh"
#include <iostream>

int main(int argc,char** argv) try {
  if(argc!=4)throw std::invalid_argument("NAME INPUT.bin OUTPUT.bin");
  auto res=create_normal_stream_resources(1,114);
  auto s=res.streams[0];
  Numeric w(argv[1],argv[2]);
  if(w.image)throw std::invalid_argument("matrix input required");
  cudaEvent_t start,done;
  CUDA_CHECK(cudaEventCreate(&start));
  CUDA_CHECK(cudaEventCreate(&done));
  auto run=[&](){
    CUDA_CHECK(cudaEventRecord(start,s));
    w.reduce(1,w.x,w.a,s);
    thrust::transform(thrust::cuda::par_nosync.on(s),w.a,w.a+w.n,w.y,w.b,thrust::minus<float>());
    w.reduce(2,w.b,w.d,s);
    CUDA_CHECK(cudaEventRecord(done,s));
    CUDA_CHECK(cudaDeviceSynchronize());
    float ms;
    CUDA_CHECK(cudaEventElapsedTime(&ms,start,done));
    return ms;
  };
  for(int j=0;j<3;j++)run();
  std::vector<float> times(30);
  for(float& ms:times)ms=run();
  auto gpu=w.output();
  std::ofstream out(argv[3],std::ios::binary);
  out.exceptions(std::ios::badbit|std::ios::failbit);
  out.write(reinterpret_cast<const char*>(gpu.data()),gpu.size()*sizeof(float));
  std::cout<<"residual_ms"<<std::setprecision(10);
  for(float t:times)std::cout<<","<<t;
  std::cout<<"\n";
  CUDA_CHECK(cudaEventDestroy(done));
  CUDA_CHECK(cudaEventDestroy(start));
  destroy_runtime_resources(res);
  return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
