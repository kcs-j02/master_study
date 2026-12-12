// NVIDIA HSOpticalFlow: same numerical kernels, grids, textures and iteration counts.
// Build the dependencies once, respecting producer/consumer and buffer reuse.
#ifdef USE_JOINT
#include "../joint/runner.cuh"
#else
#include "runner.cuh"
#endif
#include "flowCUDA.cu"
#include <helper_image.h>
#include <cstring>

int main(int argc, char **argv) {
    if (argc!=4 || std::string(argv[1])!="flow") return 2;
    const std::string mode=argv[2], dir=argv[3];
    constexpr int W=640,H=480,N=W*H,levels=5;
    constexpr int iterations=500,warps=3;
    constexpr float alpha=.2f;
    OK(cudaSetDevice(0));
    std::vector<float> input[2],gold[2];
    for(int i=0;i<2;i++) {
        unsigned w=0,h=0;
        unsigned char *rgba=nullptr;
        auto file=dir+(i?"/frame11.ppm":"/frame10.ppm");
        if (!sdkLoadPPM4ub(file.c_str(),&rgba,&w,&h) || w!=W || h!=H) return 3;
        input[i].resize(N);
        for (int k=0;k<N;k++) input[i][k]=float(rgba[k*4])/255.f;
        free(rgba);
        gold[i].resize(N);
    }
    if(mode=="time")
        ComputeFlowCUDA(input[0].data(),input[1].data(),W,H,W,alpha,levels,warps,iterations,
                        gold[0].data(),gold[1].data());
    std::vector<float*> buffers;
    auto alloc=[&](int n) {
        float *p;
        OK(cudaMalloc(&p,n*4));
        buffers.push_back(p);
        return p;
    };
    std::vector<cudaTextureObject_t> textures;
    auto texture=[&](float *ptr,int w,int h,int stride) {
        cudaResourceDesc r{};
        r.resType=cudaResourceTypePitch2D;
        auto &p=r.res.pitch2D;
        p.devPtr=ptr; p.desc=cudaCreateChannelDesc<float>();
        p.width=w; p.height=h; p.pitchInBytes=stride*4;
        cudaTextureDesc d{};
        d.normalizedCoords=true; d.filterMode=cudaFilterModeLinear;
        d.addressMode[0]=d.addressMode[1]=cudaAddressModeMirror;
        d.readMode=cudaReadModeElementType;
        cudaTextureObject_t obj;
        OK(cudaCreateTextureObject(&obj,&r,&d,nullptr));
        textures.push_back(obj);
        return obj;
    };
    std::vector<Task> tasks;
    auto add=[&](std::vector<int> deps,std::function<void(cudaStream_t)> fn) {
        deps.erase(std::remove(deps.begin(),deps.end(),-1),deps.end());
        tasks.push_back({deps,fn}); return int(tasks.size())-1;
    };
    auto clear=[&](float *ptr,int dep) {
        return add({dep},[=](cudaStream_t s){OK(cudaMemsetAsync(ptr,0,N*4,s));});
    };
    int down[levels][2];
    cudaTextureObject_t image[levels][2];
    for (int l=0;l<levels;l++) {
        int w=W>>l, h=H>>l, stride=iAlignUp(w);
        for(int i=0;i<2;i++) {
            auto frame=alloc(stride*h);
            if(!l) {
                OK(cudaMemcpy(frame,input[i].data(),N*4,cudaMemcpyHostToDevice));
                down[l][i]=-1;
            } else {
                auto fine=image[l-1][i];
                down[l][i]=add({down[l-1][i]},[=](cudaStream_t s){
                    DownscaleKernel<<<dim3(iDivUp(w,32),iDivUp(h,8)),dim3(32,8),0,s>>>(w,h,stride,frame,fine);
                });
            }
            image[l][i]=texture(frame,w,h,stride);
        }
    }
    float *u=alloc(N), *v=alloc(N), *nu=alloc(N), *nv=alloc(N);
    float *du=alloc(N), *dv=alloc(N), *du1=alloc(N), *dv1=alloc(N);
    float *ix=alloc(N), *iy=alloc(N), *iz=alloc(N), *tmp=alloc(N);
    int readyU=clear(u,-1),readyV=clear(v,-1),lastU=-1,lastV=-1,prevSolver=-1;
    for(int l=levels-1;l>=0;--l) {
        const int w=W>>l,h=H>>l,stride=iAlignUp(w);
        const auto source=image[l][0], target=image[l][1], warped=texture(tmp,w,h,stride);
        dim3 blocks(iDivUp(w,32),iDivUp(h,6)),threads(32,6);
        for(int j=0;j<warps;j++) {
            // The last adds read du/dv. Both ping-pong buffers are re-used.
            int a=clear(du,lastU), b=clear(dv,lastV), c=clear(du1,prevSolver), d=clear(dv1,prevSolver);
            int move=add({down[l][1],readyU,readyV},[=](cudaStream_t s){
                WarpingKernel<<<blocks,threads,0,s>>>(w,h,stride,u,v,tmp,target);
            });
            int diff=add({move,down[l][0]},[=](cudaStream_t s){
                ComputeDerivativesKernel<<<blocks,threads,0,s>>>(w,h,stride,ix,iy,iz,source,warped);
            });
            for(int k=0;k<iterations;k++) {
                auto deps=k?std::vector<int>{prevSolver}:std::vector<int>{a,b,c,d,diff};
                prevSolver=add(deps,[=](cudaStream_t s){
                    JacobiIteration<32,6><<<blocks,threads,0,s>>>(du,dv,ix,iy,iz,w,h,stride,alpha,du1,dv1);
                });
                std::swap(du,du1); std::swap(dv,dv1);
            }
            int count=h*stride;
            readyU=lastU=add({prevSolver},[=](cudaStream_t s){
                AddKernel<<<iDivUp(count,256),256,0,s>>>(u,du,count,u);
            });
            readyV=lastV=add({prevSolver},[=](cudaStream_t s){
                AddKernel<<<iDivUp(count,256),256,0,s>>>(v,dv,count,v);
            });
        }
        if(l) {
            auto tx=texture(u,w,h,stride),ty=texture(v,w,h,stride);
            int ws=iAlignUp(w*2);
            dim3 grid(iDivUp(w*2,32),iDivUp(h*2,8));
            readyU=add({readyU},[=](cudaStream_t s){
                UpscaleKernel<<<grid,dim3(32,8),0,s>>>(2*w,2*h,ws,2.f,nu,tx);
            });
            readyV=add({readyV},[=](cudaStream_t s){
                UpscaleKernel<<<grid,dim3(32,8),0,s>>>(2*w,2*h,ws,2.f,nv,ty);
            });
            std::swap(u,nu); std::swap(v,nv);
        }
    }
    auto verify=[&](){
        std::vector<float> values(N);
        for(int i=0;i<2;i++) {
            OK(cudaMemcpy(values.data(),i?v:u,N*4,cudaMemcpyDeviceToHost));
            if(memcmp(values.data(),gold[i].data(),N*4)) throw std::runtime_error("flow mismatch");
        }
    };
    auto reset=[&](){OK(cudaMemset(u,0xff,N*4));OK(cudaMemset(v,0xff,N*4));};
    evaluate("flow",mode,tasks,verify,reset);
    for(auto t:textures) OK(cudaDestroyTextureObject(t));
    for(auto p:buffers) OK(cudaFree(p));
}
