#include "../matrix_add/common.cuh"
#include <cublas_v2.h>

// The same grid of 16,384 blocks, 256 threads per block, for all four operations.
constexpr int M=2048, K=4096, elems=M*K, tile=16;
constexpr int nBlocks=M*M/(tile*tile);
constexpr int rounds=10, repeats=10;
static_assert(elems==2*nBlocks*256);
const char *names[]={"scale2","scale3","add","product"};
template<int op>
__global__ void elementwise(const float *__restrict__ x,const float *__restrict__ y,float *z) {
    int tid=blockIdx.x*256+threadIdx.x;
    #pragma unroll
    for(int j=0;j<2;j++){
        int i=tid+j*nBlocks*256;
        if constexpr(op==0) z[i]=2*x[i];
        if constexpr(op==1) z[i]=3*y[i];
        if constexpr(op==2) z[i]=x[i]+y[i];
    }
}
// Each block computes a 16x16 tile of X Y^T in FP32. No Tensor Core instructions.
__global__ void matmul(const float *__restrict__ x,const float *__restrict__ y,float *z){
    __shared__ float a[tile][tile],b[tile][tile+1];
    int r=threadIdx.y,c=threadIdx.x;
    int row=blockIdx.y*tile+r,col=blockIdx.x*tile+c;
    float sum=0;
    for(int base=0;base<K;base+=tile){
        a[r][c]=x[row*K+base+c];
        b[r][c]=y[(blockIdx.x*tile+r)*K+base+c];
        __syncthreads();
        #pragma unroll
        for(int j=0;j<tile;j++)sum=fmaf(a[r][j],b[c][j],sum);
        __syncthreads();
    }
    z[row*M+col]=sum;
}
int main(){
    OK(cudaSetDevice(0));
    cudaDeviceProp prop{}; OK(cudaGetDeviceProperties(&prop,0));
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0)); OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    fprintf(stderr,"%s SM=%d L2=%d grid=%d threads=256\n",prop.name,prop.multiProcessorCount,prop.l2CacheSize,nBlocks);
    float *x,*y,*z; void *scrub;
    for(float** a:{&x,&y,&z})OK(cudaMalloc(a,4*elems));
    OK(cudaMalloc(&scrub,flush_bytes));
    std::mt19937 rng(811);
    std::vector<float> X(elems),Y(elems),out(elems),ref(M*M);
    // Small integers keep every dot product exactly representable in FP32.
    for(int i=0;i<elems;i++){X[i]=int(rng()%31)-15;Y[i]=int(rng()%31)-15;}
    OK(cudaMemcpy(x,X.data(),4*elems,cudaMemcpyHostToDevice));
    OK(cudaMemcpy(y,Y.data(),4*elems,cudaMemcpyHostToDevice));
    cublasHandle_t h;
    if(cublasCreate(&h)!=CUBLAS_STATUS_SUCCESS)return 2;
    float one=1,zero=0;
    if(cublasSgemm(h,CUBLAS_OP_T,CUBLAS_OP_N,M,M,K,&one,y,K,x,K,&zero,z,M)!=CUBLAS_STATUS_SUCCESS)return 3;
    OK(cudaMemcpy(ref.data(),z,4*M*M,cudaMemcpyDeviceToHost));
    if(cublasDestroy(h)!=CUBLAS_STATUS_SUCCESS)return 4;
    for(int i=0;i<128;i++){
        int r=rng()%M,c=rng()%M,v=0;
        for(int j=0;j<K;j++)v+=int(X[r*K+j])*int(Y[c*K+j]);
        if(v!=ref[r*M+c])return 5;
    }
    std::vector<Stream> gc;
    for(int sm=8;sm<=112;sm+=8){gc.push_back(Stream{sm});gc.back().init(dev,full);}
    cudaEvent_t start,end; OK(cudaEventCreate(&start)); OK(cudaEventCreate(&end));
    auto launch=[&](int op,cudaStream_t s){
        switch(op){
            case 0:elementwise<0><<<nBlocks,256,0,s>>>(x,y,z);break;
            case 1:elementwise<1><<<nBlocks,256,0,s>>>(x,y,z);break;
            case 2:elementwise<2><<<nBlocks,256,0,s>>>(x,y,z);break;
            case 3:matmul<<<dim3(M/tile,M/tile),dim3(tile,tile),0,s>>>(x,y,z);break;
        }
    };
    // Verify every output for each partition before timing.
    for(auto &g:gc)for(int op=0;op<4;op++){
        int n=op==3?M*M:elems;
        OK(cudaMemsetAsync(z,0xff,n*4,g.stream));
        launch(op,g.stream); OK(cudaGetLastError()); OK(cudaStreamSynchronize(g.stream));
        OK(cudaMemcpy(out.data(),z,n*4,cudaMemcpyDeviceToHost));
        for(int i=0;i<n;i++)if(out[i]!=(op==3?ref[i]:op==0?2*X[i]:op==1?3*Y[i]:X[i]+Y[i]))return 6;
    }
    fprintf(stderr,"verified all outputs on all 14 GC partitions\n");
    for(int j=0;j<100;j++)launch(3,gc.back().stream);
    OK(cudaDeviceSynchronize());
    std::vector<std::pair<int,int>> jobs;
    for(int j=0;j<int(gc.size());j++)for(int op=0;op<4;op++)jobs.emplace_back(j,op);
    puts("round,rep,kernel,sm,two_pass_us");
    for(int r=0;r<rounds;r++){
        std::shuffle(jobs.begin(),jobs.end(),rng);
        for(auto [j,op]:jobs){
            auto s=gc[j].stream;
            for(int k=-1;k<repeats;k++){
                OK(cudaMemsetAsync(scrub,(r+1)*11+k,flush_bytes,s));
                OK(cudaEventRecord(start,s));
                launch(op,s); launch(op,s);
                OK(cudaEventRecord(end,s)); OK(cudaEventSynchronize(end));
                OK(cudaGetLastError());
                if(k>=0)printf("%d,%d,%s,%d,%.6f\n",r,k,names[op],gc[j].limit,elapsed(start,end));
            }
        }
        fflush(stdout);
        fprintf(stderr,"round %d complete\n",r+1);
    }
    OK(cudaEventDestroy(start));OK(cudaEventDestroy(end));
    for(auto &g:gc)g.close();
    for(float *p:{x,y,z})OK(cudaFree(p));
    OK(cudaFree(scrub));
}
