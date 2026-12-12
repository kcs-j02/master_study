#pragma once
#include "dag_runner.cuh"
#include "cuembed/include/embedding_lookup.cuh"
#include "convolutionSeparable.cu"

struct Workload {
  Buffers pool;
  std::string name;
  int n,m,k,h,count;
  float *x=nullptr,*y=nullptr,*a,*b,*c,*d;
  int *p=nullptr,*q=nullptr,*r=nullptr,*t=nullptr;
  size_t scratch_bytes[3]={};
  void* scratch[3]={};
  void sum(int task,float* values,int* ids,int* offsets,float* result,cudaStream_t s){
    auto input=thrust::make_permutation_iterator(values,ids);
    CUDA_CHECK(cub::DeviceSegmentedReduce::Sum(scratch[task],scratch_bytes[task],
               input,result,n,offsets,offsets+1,s));
  }
  Workload(std::string app,std::string path):name(app){
    std::ifstream file(path,std::ios::binary);
    file.exceptions(std::ios::failbit|std::ios::badbit);
    std::array<int,4> dims;
    file.read(reinterpret_cast<char*>(dims.data()),sizeof(dims));
    n=dims[0];m=dims[1];k=dims[2];h=dims[3];
    if(name=="image" && n>0 && n<=4096 && m>0 && m<=12288 && n%128==0 && m%64==0){
      count=n*m; x=pool.read<float>(file,count);
      float weights[KERNEL_LENGTH],z=0;
      for(int i=-KERNEL_RADIUS;i<=KERNEL_RADIUS;i++){
        weights[i+KERNEL_RADIUS]=float(std::exp(-double(i*i)/8.0));z+=weights[i+KERNEL_RADIUS];
      }
      for(float& w:weights) w/=z;
      setConvolutionKernel(weights);
    }else if(name=="movie" && n==4096 && m>0 && m<50000 && k==1128 && h==32){
      count=n*k; x=pool.read<float>(file,m*k);
      p=pool.read<int>(file,n*h); q=pool.read<int>(file,n*h);
    }else if(name=="graph" && ((n==875713 && m==5105039) ||
              (n==685230 && m==7600595) || (n==281903 && m==2312497) ||
              (n==325729 && m==1497134))){
      count=n;
      p=pool.read<int>(file,n+1);q=pool.read<int>(file,m);
      r=pool.read<int>(file,n+1);t=pool.read<int>(file,m);
      x=pool.read<float>(file,n); y=pool.read<float>(file,n);
    }else throw std::runtime_error("invalid input shape");
    a=pool.make<float>(count);b=pool.make<float>(count);
    c=pool.make<float>(count);d=pool.make<float>(count);
    if(name=="graph"){
      sum(1,x,t,r,a,0);sum(0,y,q,p,b,0);sum(2,a,q,p,c,0);
      for(int i=0;i<3;i++)scratch[i]=pool.make<unsigned char>(std::max(size_t(1),scratch_bytes[i]));
    }
  }
  void launch(int task,cudaStream_t s) {
    auto policy=thrust::cuda::par_nosync.on(s);
    if(name=="graph"){
      // G[row=source, col=destination]. p,q are CSR(G), r,t are CSR(G^T).
      if(task==1) sum(1,x,t,r,a,s);
      if(task==0) sum(0,y,q,p,b,s);
      if(task==2) sum(2,a,q,p,c,s);
      if(task==3) thrust::transform(policy,c,c+count,b,d,thrust::plus<float>());
    } else if(name=="movie"){
      if(task==0 || task==1)
        cuembed::EmbeddingForward<float,float,int,int>(x,k,task==1?p:q,nullptr,
                nullptr,n,h,cuembed::CombineMode::kMean,task==1?a:b,s);
      if(task==2) thrust::transform(policy,a,a+count,a,c,thrust::plus<float>());
      if(task==3) thrust::transform(policy,c,c+count,b,d,thrust::minus<float>());
    } else {
      // Use the upstream launch geometry with the chosen stream.
      if(task==1) convolutionRowsKernel<<<dim3(n/128,m/4),dim3(16,4),0,s>>>(a,x,n,m,n);
      if(task==0) thrust::transform(policy,x,x+count,x,b,thrust::plus<float>());
      if(task==2) convolutionColumnsKernel<<<dim3(n/16,m/64),dim3(16,8),0,s>>>(c,a,n,m,n);
      if(task==3) thrust::transform(policy,b,b+count,c,d,thrust::minus<float>());
    }
    CUDA_CHECK(cudaGetLastError());
  }
  std::vector<float> output(){
    std::vector<float> result(count);
    CUDA_CHECK(cudaMemcpy(result.data(),d,count*sizeof(float),cudaMemcpyDeviceToHost));
    return result;
  }
};

