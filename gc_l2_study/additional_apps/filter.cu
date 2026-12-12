#include "../joint/runner.cuh"
#include <cstring>
#ifdef BOX
#include "boxFilter_kernel.cu"
#else
#include "convolutionTexture.cu"
#endif
struct Image {
    int w,h;
    cudaArray *a=nullptr,*b=nullptr;
    cudaTextureObject_t read{},tmp{};
    uint *z,*out;
    std::vector<uint> gold;
};
cudaTextureObject_t texture(cudaArray *a,bool color) {
    cudaResourceDesc r{};
    r.resType=cudaResourceTypeArray;r.res.array.array=a;
    cudaTextureDesc d{};
    d.filterMode=cudaFilterModeLinear;
    d.addressMode[0]=d.addressMode[1]=cudaAddressModeWrap;
    d.readMode=color?cudaReadModeNormalizedFloat:cudaReadModeElementType;
    cudaTextureObject_t t;
    OK(cudaCreateTextureObject(&t,&r,&d,nullptr));
    return t;
}
int main(int argc,char **argv) {
    if(argc!=4)return 1;
    std::string job=argv[1],mode=argv[2];
    std::ifstream data(argv[3],std::ios::binary);
    OK(cudaSetDevice(0));
    constexpr int count=24;
#ifdef BOX
    constexpr int stages=2,radius=14,nt=64;
    if(job!="box"&&job!="teapot")return 2;
    StopWatchInterface *timer=nullptr;sdkCreateTimer(&timer);
#else
    constexpr int stages=3;
    if(job!="texture")return 2;
    float coeff[KERNEL_LENGTH];
    srand(2009);for(auto &k:coeff)k=float(rand()%16);
    setConvolutionKernel(coeff);
#endif
    std::vector<Image> frames(count);
    for(auto &f:frames) {
        data.read((char*)&f.w,4);data.read((char*)&f.h,4);
        int w=f.w,h=f.h,n=w*h;
        if(!data || w%64 || h%64 || n!=(job=="teapot"?1024*1024:512*768))return 3;
        std::vector<unsigned char> gray(n),rgba(n*4);
        data.read((char*)gray.data(),n);
        data.read((char*)rgba.data(),n*4);
        if(!data)return 4;
        OK(cudaMalloc(&f.z,n*4));OK(cudaMalloc(&f.out,n*4));
#ifdef BOX
        auto desc=cudaCreateChannelDesc<uchar4>();
        OK(cudaMallocArray(&f.a,&desc,w,h));
        OK(cudaMemcpy2DToArray(f.a,0,0,rgba.data(),4*w,4*w,h,cudaMemcpyHostToDevice));
        f.read=texture(f.a,true);
        if(mode=="time") {
            initTexture(w,h,rgba.data(),true);
            boxFilterRGBA(nullptr,f.z,f.out,w,h,radius,1,nt,timer);
            freeTextures();
        }
#else
        std::vector<float> input(gray.begin(),gray.end());
        auto desc=cudaCreateChannelDesc<float>();
        OK(cudaMallocArray(&f.a,&desc,w,h));OK(cudaMallocArray(&f.b,&desc,w,h));
        OK(cudaMemcpy2DToArray(f.a,0,0,input.data(),4*w,4*w,h,cudaMemcpyHostToDevice));
        f.read=texture(f.a,false); f.tmp=texture(f.b,false);
        if(mode=="time"){
            convolutionRowsGPU((float*)f.z,f.a,w,h,f.read);
            OK(cudaMemcpy2DToArray(f.b,0,0,f.z,w*4,w*4,h,cudaMemcpyDeviceToDevice));
            convolutionColumnsGPU((float*)f.out,f.b,w,h,f.tmp);
        }
#endif
        if(mode=="time"){
            f.gold.resize(n);
            OK(cudaMemcpy(f.gold.data(),f.out,n*4,cudaMemcpyDeviceToHost));
        }
    }
#ifdef BOX
    sdkDeleteTimer(&timer);
#endif
    OK(cudaDeviceSynchronize());
    std::vector<Task> tasks;
    for(int phase=0;phase<stages;phase++)for(int i=0;i<count;i++){
        auto &f=frames[i];
        int w=f.w,h=f.h;
        auto z=f.z,out=f.out;
        auto t=f.read;
#ifndef BOX
        auto b=f.b;auto u=f.tmp;
#endif
        std::vector<int> pred;
        if(phase)pred.push_back((phase-1)*count+i);
        tasks.push_back({pred,[=](cudaStream_t s){
#ifdef BOX
            if(!phase)d_boxfilter_rgba_x<<<h/nt,nt,0,s>>>(z,w,h,radius,t);
            else d_boxfilter_rgba_y<<<w/nt,nt,0,s>>>(z,out,w,h,radius);
#else
            dim3 block(16,12),grid(iDivUp(w,16),iDivUp(h,12));
            if(phase==0)convolutionRowsKernel<<<grid,block,0,s>>>((float*)z,w,h,t);
            if(phase==1)OK(cudaMemcpy2DToArrayAsync(b,0,0,z,w*4,w*4,h,cudaMemcpyDeviceToDevice,s));
            if(phase==2)convolutionColumnsKernel<<<grid,block,0,s>>>((float*)out,w,h,u);
#endif
        }});
    }
    auto verify=[&](){
        for(auto &f:frames){
            std::vector<uint> values(f.w*f.h);
            OK(cudaMemcpy(values.data(),f.out,values.size()*4,cudaMemcpyDeviceToHost));
            if(values!=f.gold)throw std::runtime_error("output mismatch");
        }
    };
    auto reset=[&](){
        for(auto &f:frames){
            OK(cudaMemset(f.out,0xff,4*f.w*f.h));OK(cudaMemset(f.z,0xff,4*f.w*f.h));
        }
    };
    evaluate(job,mode,tasks,verify,reset);
    for(auto &f:frames){
        OK(cudaDestroyTextureObject(f.read)); OK(cudaFreeArray(f.a));
        if(f.b){OK(cudaDestroyTextureObject(f.tmp));OK(cudaFreeArray(f.b));}
        OK(cudaFree(f.z)); OK(cudaFree(f.out));
    }
}
