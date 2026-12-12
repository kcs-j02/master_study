#pragma once
// The same four-task schedule, using CUB/Thrust on numerical data.
#include "dag_runner.cuh"
#include <thrust/iterator/counting_iterator.h>
#include <thrust/iterator/transform_iterator.h>

struct Entry {
  const int *col;
  const float *weight, *v;
  __host__ __device__ float operator()(int i) const {return weight[i]*v[col[i]];}
};
struct Window {
  const float *v;
  int w,h;
  __host__ __device__ float operator()(int i) const {
    int pixel=i/9, offset=i%9, row=pixel/(w-2);
    int plane=row/(h-2);
    int top_left=plane*h*w+(row%(h-2))*w+pixel%(w-2);
    return v[top_left+(offset/3)*w+offset%3];
  }
};
struct Offset {
  __host__ __device__ int operator()(int i) const {return 9*i;}
};
struct Variance {
  __host__ __device__ float operator()(float second,float first) const {
    float mean=first/9.f;
    return second/9.f-mean*mean;
  }
};

struct Numeric {
  Buffers pool;
  int n,m,count;
  bool image;
  float *x,*y=nullptr,*weights=nullptr,*a,*b,*c,*d;
  int *ptr=nullptr,*col=nullptr;
  int *tptr=nullptr,*tcol=nullptr;
  float *tweights=nullptr;
  size_t bytes[3]={};
  void* scratch[3]={};
  void reduce(int task,float* input,float* output,cudaStream_t s){
    auto i=thrust::make_counting_iterator(0);
    if(image){
      auto indices=thrust::make_transform_iterator(i,Offset{});
      auto values=thrust::make_transform_iterator(i,Window{input,n,m});
      CUDA_CHECK(cub::DeviceSegmentedReduce::Sum(scratch[task],bytes[task],
                 values,output,count,indices,indices+1,s));
    }else{
      auto indices=task==1?ptr:tptr;
      auto values=thrust::make_transform_iterator(i,Entry{task==1?col:tcol,task==1?weights:tweights,input});
      CUDA_CHECK(cub::DeviceSegmentedReduce::Sum(scratch[task],bytes[task],
                 values,output,count,indices,indices+1,s));
    }
  }
  Numeric(const std::string& name,const std::string& path):image(name=="DIV2K"){
    std::ifstream file(path,std::ios::binary);
    file.exceptions(std::ios::failbit|std::ios::badbit);
    std::array<int,4> dims;
    file.read(reinterpret_cast<char*>(dims.data()),sizeof(dims));
    n=dims[0];m=dims[1];
    if(image && n==2040 && m==1356 && dims[2]==3 && dims[3]==1){
      count=(n-2)*(m-2)*3;
      x=pool.read<float>(file,n*m*3);
    }else if(!image && (dims[2]==0 || dims[2]==1) && dims[3]==0 && n>0 && n<2000000 && m>0 && m<10000000){
      count=n;
      ptr=pool.read<int>(file,n+1);
      col=pool.read<int>(file,m);
      weights=pool.read<float>(file,m);
      x=pool.read<float>(file,n);
      y=pool.read<float>(file,n);
      tptr=dims[2]?pool.read<int>(file,n+1):ptr;
      tcol=dims[2]?pool.read<int>(file,m):col;
      tweights=dims[2]?pool.read<float>(file,m):weights;
    }else throw std::runtime_error("invalid numerical input");
    a=pool.make<float>(image?n*m*3:n);
    b=pool.make<float>(count);
    c=pool.make<float>(count);
    d=pool.make<float>(count);
    if(!image)reduce(1,x,a,0);
    reduce(0,image?x:y,b,0);
    reduce(2,a,c,0);
    for(int i=0;i<3;i++)
      if(i!=1 || !image) scratch[i]=pool.make<unsigned char>(std::max(size_t(1),bytes[i]));
  }
  void launch(int task,cudaStream_t s){
    auto policy=thrust::cuda::par_nosync.on(s);
    if(task==1){
      if(image)thrust::transform(policy,x,x+n*m*3,x,a,thrust::multiplies<float>());
      else reduce(1,x,a,s);
    }
    if(task==0)reduce(0,image?x:y,b,s);
    if(task==2)reduce(2,a,c,s);
    if(task==3){
      if(image)thrust::transform(policy,c,c+count,b,d,Variance{});
      else thrust::transform(policy,c,c+count,b,d,thrust::minus<float>());
    }
    CUDA_CHECK(cudaGetLastError());
  }
  std::vector<float> output(){
    std::vector<float> result(count);
    CUDA_CHECK(cudaMemcpy(result.data(),d,count*sizeof(float),cudaMemcpyDeviceToHost));
    return result;
  }
};

