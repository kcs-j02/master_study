// The rank policy and ID-order control are shared with slides 26-29.
#include "../importance_static/driver.cuh"

constexpr int pixels=4096*2048, width=128;
__global__ void weighted(const float4* __restrict__ features,const int* __restrict__ src,
                         const float* __restrict__ weight,float4* out) {
  const int lane=threadIdx.x%32;
  for(int row=(blockIdx.x*blockDim.x+threadIdx.x)/32;row<bags;row+=gridDim.x*8) {
    float4 s={};
    for(int j=0;j<64;j+=8) {
      float4 v[8];
      #pragma unroll
      for(int k=0;k<8;k++) v[k]=features[32*src[row*64+j+k]+lane];
      #pragma unroll
      for(int k=0;k<8;k++) {
        float w=weight[row*64+j+k];
        s.x+=v[k].x*w; s.y+=v[k].y*w; s.z+=v[k].z*w; s.w+=v[k].w*w;
      }
    }
    out[row*32+lane]=s;
  }
}
__global__ void add_relations(const float* a,const float* b,float* out) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  out[i]=(a[i]+b[i])/64.f;
}

// One warp per candidate, with 64 candidates per query.
template<bool distance>
__global__ void similarity(const float4* __restrict__ items, const float4* __restrict__ queries,
                           const int* __restrict__ ids, float* out) {
  int lane=threadIdx.x%32;
  for(int i=(blockIdx.x*blockDim.x+threadIdx.x)/32;i<bags*64;i+=gridDim.x*8){
    float4 x=items[ids[i]*32+lane], y=queries[i/64*32+lane];
    float s;
    if(distance){
      float a=x.x-y.x,b=x.y-y.y,c=x.z-y.z,d=x.w-y.w;
      s=a*a+b*b+c*c+d*d;
    } else s=x.x*y.x+x.y*y.y+x.z*y.z+x.w*y.w;
    for(int k=16;k;k/=2) s+=__shfl_down_sync(0xffffffff,s,k);
    if(!lane) out[i]=s;
  }
}
__global__ void rbf(float* d) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  d[i]=expf(-d[i]/128.f);
}
__global__ void best_match(const float* a,const float* b,const int* ids,int* out) {
  int i=blockIdx.x*blockDim.x+threadIdx.x, lane=i%32, at=(i/32)*64+lane;
  float score=a[at]+b[at]/128.f;
  float second=a[at+32]+b[at+32]/128.f;
  if(second>score) {score=second;at+=32;}
  for(int k=16;k;k/=2) {
    float other=__shfl_down_sync(0xffffffff,score,k);
    int idx=__shfl_down_sync(0xffffffff,at,k);
    if(other>score) {score=other;at=idx;}
  }
  if(!lane) out[i/32]=ids[at];
}
__global__ void build_lut(float4* lut,int side,float gain){
  for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<side*side*side;i+=gridDim.x*blockDim.x){
    float r=float(i%side)/(side-1),g=float(i/side%side)/(side-1),b=float(i/side/side)/(side-1);
    lut[i]=make_float4(gain*r+0.03f*g,g+0.01f*b,b/gain,1);
  }
}
__device__ float4 blend(float4 a,float4 b,float t) {
  return make_float4(a.x+t*(b.x-a.x),a.y+t*(b.y-a.y),a.z+t*(b.z-a.z),1);
}
__global__ void grade(const float4* __restrict__ lut,int side,const float4* rgb,float4* out) {
  for(int i=blockIdx.x*blockDim.x+threadIdx.x;i<pixels;i+=gridDim.x*blockDim.x){
    auto p=rgb[i];
    float x=(p.x+1)*0.5f*(side-1), y=(p.y+1)*0.5f*(side-1), z=(p.z+1)*0.5f*(side-1);
    int j=int(x)+side*(int(y)+side*int(z));
    float4 v[4];
    #pragma unroll
    for(int q=0;q<4;q++){
      int base=j+(q%2)*side+(q/2)*side*side;
      v[q]=blend(lut[base],lut[base+1],x-int(x));
    }
    out[i]=blend(blend(v[0],v[1],y-int(y)),blend(v[2],v[3],y-int(y)),z-int(z));
  }
}
__global__ void compress(float4* a){
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  float4 p=a[i]; a[i]=make_float4(p.x/(1+p.x),p.y/(1+p.y),p.z/(1+p.z),1);
}
__global__ void dissolve(const float4* a,const float4* b,float4* out) {
  int i=blockIdx.x*blockDim.x+threadIdx.x;
  out[i]=blend(a[i],b[i],0.5f);
}
void measure(char** argv, unsigned seed) {
  std::string app=argv[1], policy=argv[2];
  int gc=std::stoi(argv[3]), blocks=std::stoi(argv[4]), reps=std::stoi(argv[6]);
  bool profile=std::stoi(argv[7]);
  if((app!="rec" && app!="graph" && app!="search" && app!="color") ||
     (policy!="rank" && policy!="id" && policy!="submit" && policy!="place") ||
     gc<0||gc>104||gc%8||blocks<1||reps<1||(profile&&reps!=1)) throw std::invalid_argument("condition");
  Plan plan("dag",(policy=="rank"||policy=="submit")?"rank":"id");
  if(policy=="submit" || policy=="place") std::swap(plan.trace.order[0],plan.trace.order[1]);
  auto resources=gc?create_green_context_resources({114-gc,gc}):create_normal_stream_resources(2,114);
  {
    auto& s=resources.streams;
    Table a(s.at(plan.stream(plan.a)),256,47+seed), b(s.at(plan.stream(plan.b)),256,72927344+seed);
    a.prepare(24,64);b.prepare(40,64);
    // Separate scratch space keeps addresses fixed across scheduling policies.
    std::vector<void*> allocations;
    auto buffer=[&](int n,unsigned offset){
      float* ptr;
      CUDA_CHECK(cudaMalloc(&ptr,n*sizeof(float)));allocations.push_back(ptr);
      fill_table<<<1024,256>>>(ptr,n,seed+offset);
      return ptr;
    };
    int count=app=="color"?pixels*4:(app=="graph"?bags*width:bags);
    float *out=buffer(count,121);
    int extra=app=="color"?pixels*4:bags*width;
    float *x=buffer(extra,133147063), *y=buffer(extra,458983700);
    float4 *aa=app=="color"?(float4*)buffer(extra,65):a.out;
    float4 *bb=app=="color"?(float4*)buffer(extra,66):b.out;
    if(app=="color"){
      build_lut<<<1024,256>>>(a.table,113,1.1f);
      build_lut<<<1024,256>>>(b.table,137,0.9f);
    }
    auto launch=[&](int id,cudaStream_t stream){
      bool first=id==plan.a;
      if(first||id==plan.b){
        auto& t=first?a:b;
        if(app=="rec") bag_sum<<<blocks,256,0,stream>>>(t.table,t.ids,t.out,bags,64);
        else if(app=="graph") weighted<<<blocks,256,0,stream>>>(t.table,t.ids,first?x:y,t.out);
        else if(app=="search"){
          if(first) similarity<true><<<blocks,256,0,stream>>>(a.table,(float4*)x,a.ids,(float*)aa);
          else similarity<false><<<blocks,256,0,stream>>>(b.table,(float4*)y,a.ids,(float*)bb);
        } else grade<<<blocks,256,0,stream>>>(t.table,first?113:137,(float4*)(first?x:y),first?aa:bb);
      }else if(id==2){
        if(app=="color") compress<<<pixels/256,256,0,stream>>>(aa);
        else if(app=="search") rbf<<<bags/4,256,0,stream>>>((float*)aa);
        else rectify<<<bags/2,256,0,stream>>>((float*)aa,bags*128);
      }else{
        if(app=="rec") dot_product<<<bags/8,256,0,stream>>>((float*)aa,(float*)bb,out);
        if(app=="graph") add_relations<<<bags/2,256,0,stream>>>((float*)aa,(float*)bb,out);
        if(app=="search") best_match<<<bags/8,256,0,stream>>>((float*)aa,(float*)bb,a.ids,(int*)out);
        if(app=="color") dissolve<<<pixels/256,256,0,stream>>>(aa,bb,(float4*)out);
      }
    };
    cudaEvent_t begin,done[4];
    CUDA_CHECK(cudaEventCreate(&begin));
    for(auto& e:done) CUDA_CHECK(cudaEventCreate(&e));
    auto run=[&](){
      CUDA_CHECK(cudaEventRecord(begin,s[0]));
      CUDA_CHECK(cudaStreamWaitEvent(s[1],begin,0));
      for(int id:plan.trace.order){
        auto stream=s[plan.stream(id)];
        for(int pred:plan.tasks[id].preds)
          if(plan.stream(id)!=plan.stream(pred)) CUDA_CHECK(cudaStreamWaitEvent(stream,done[pred],0));
        launch(id,stream);
        CUDA_CHECK(cudaEventRecord(done[id],stream));
      }
      CUDA_CHECK(cudaDeviceSynchronize());
      float total=0;CUDA_CHECK(cudaEventElapsedTime(&total,begin,done[3]));
      return total;
    };
    CUDA_CHECK(cudaDeviceSynchronize());
    for(int i=0;i<3;i++) run();
    std::vector<float> times(reps);
    if(profile) CUDA_CHECK(cudaProfilerStart());
    for(auto& t:times)t=run();
    if(profile) CUDA_CHECK(cudaProfilerStop());
    std::vector<float> actual(count),ref(count);
    CUDA_CHECK(cudaMemcpy(actual.data(),out,count*4,cudaMemcpyDeviceToHost));
    for(int id:{1,0,2,3})launch(id,s[0]);
    CUDA_CHECK(cudaDeviceSynchronize());
    CUDA_CHECK(cudaMemcpy(ref.data(),out,count*4,cudaMemcpyDeviceToHost));
    if(std::memcmp(ref.data(),actual.data(),count*4)) throw std::runtime_error("serial mismatch");
    std::cout<<"verified_ms,"<<seed<<std::setprecision(10);
    for(float t:times)std::cout<<","<<t;
    std::cout<<"\n";
    CUDA_CHECK(cudaEventDestroy(begin));
    for(auto e:done)CUDA_CHECK(cudaEventDestroy(e));
    for(auto p:allocations)CUDA_CHECK(cudaFree(p));
  }
  destroy_runtime_resources(resources);
}
int main(int argc,char** argv) try {
  if(argc!=8 && argc!=9)
    throw std::invalid_argument("APP POLICY SM BLOCKS SEED REPS PROFILE [INPUTS]");
  int inputs=argc==9?std::stoi(argv[8]):1;
  if(inputs<=0) throw std::invalid_argument("inputs must be positive");
  for(int i=0;i<inputs;i++) measure(argv,std::stoul(argv[5])+i*40000003u);
  return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
