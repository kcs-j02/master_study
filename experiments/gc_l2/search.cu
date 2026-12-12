// Repeated batched exact dot-product scoring against two independent catalogs.
#include "../../proposed_method/05_green_context_execution.cuh"
#include <cublas_v2.h>
#include <cuda_profiler_api.h>
#include <cstdio>
#include <array>

#define BLAS(x) do { auto status = (x); if (status != CUBLAS_STATUS_SUCCESS) throw std::runtime_error(cublasGetStatusString(status)); } while (0)
__global__ void init_values(float* x, int n, unsigned seed) {
  for (int i=blockIdx.x*blockDim.x+threadIdx.x; i<n; i+=gridDim.x*blockDim.x) {
    unsigned v=(i+seed)*2654435761u;
    v=(v^(v>>16))*2246822519u;
    x[i]=(int(v>>24)-128)*0.0078125f;
  }
}
float* alloc(int n, int seed) {
  float* p;
  CUDA_CHECK(cudaMalloc(&p,n*sizeof(float)));
  init_values<<<512,256>>>(p,n,seed);
  return p;
}
struct Catalog {
  float *data, *queries, *scores;
  cublasHandle_t handle;
  cudaStream_t stream;
  Catalog(cudaStream_t s, int seed):stream(s) {
    BLAS(cublasCreate(&handle));
    BLAS(cublasSetStream(handle,s));
    data=alloc(32<<20,seed);
    queries=alloc(8<<20,seed+171);
    scores=alloc(16<<20,seed+313);
  }
  void score(int m,int b,int k,int i) {
    float alpha=1, beta=0;
    BLAS(cublasSgemm(handle,CUBLAS_OP_T,CUBLAS_OP_N,m,b,k,&alpha,data,k,queries+i*b*k,k,&beta,scores,m));
  }
  ~Catalog(){
    cublasDestroy(handle);
    cudaFree(data); cudaFree(queries); cudaFree(scores);
  }
};
int main(int argc,char** argv) {
  if(argc<2) return 1;
  const int gc=atoi(argv[1]);
  auto res=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(2,114);
  {
    Catalog a(res.streams[0],47),b(res.streams[1],7135);
    cudaEvent_t start,doneA,doneB;
    for(auto p:{&start,&doneA,&doneB}) CUDA_CHECK(cudaEventCreate(p));
    auto run=[&](int mb,int batch,int dim,int n,int reps,bool profile) {
      int m=mb*262144/dim;
      if(m<=0||m*dim>32<<20||batch*dim*n>8<<20||m*batch>16<<20) throw std::runtime_error("shape");
      auto launch=[&](){
        for (int i=0;i<n;i++){
          b.score(m,batch,dim,i);
          a.score(m,batch,dim,i);
        }
      };
      launch();
      CUDA_CHECK(cudaDeviceSynchronize());
      if(profile) CUDA_CHECK(cudaProfilerStart());
      for(int r=0;r<reps;r++){
        CUDA_CHECK(cudaEventRecord(start,a.stream));
        CUDA_CHECK(cudaStreamWaitEvent(b.stream,start,0));
        launch();
        CUDA_CHECK(cudaEventRecord(doneA,a.stream));
        CUDA_CHECK(cudaEventRecord(doneB,b.stream));
        CUDA_CHECK(cudaDeviceSynchronize());
        if(profile) CUDA_CHECK(cudaProfilerStop());
        float t1,t2;
        CUDA_CHECK(cudaEventElapsedTime(&t1,start,doneA));
        CUDA_CHECK(cudaEventElapsedTime(&t2,start,doneB));
        printf("%d,%d,%d,%d,%d,%d,%.6f,%.6f,%.6f\n",gc,mb,batch,dim,n,r,t1,t2,std::max(t1,t2));
      }
    };
    if(argc==6) run(atoi(argv[2]),atoi(argv[3]),atoi(argv[4]),atoi(argv[5]),1,true);
    else for(int mb:{8,16,24,28,32,36,40,44,48,56,64}) for(int batch:{1,4,16,32,64,128}) for(int dim:{256,1024}) run(mb,batch,dim,24,4,false);
    for(auto p:{start,doneA,doneB}) CUDA_CHECK(cudaEventDestroy(p));
  }
  destroy_runtime_resources(res);
}
