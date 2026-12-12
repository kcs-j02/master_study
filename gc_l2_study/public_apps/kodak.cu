#ifdef USE_JOINT
#include "../joint/runner.cuh"
#else
#include "runner.cuh"
#endif
#include "convolutionSeparable.cu"
#include "recursiveGaussian_cuda.cu"
#define main dct_sample_main
#include "dct8x8.cu"
#undef main
#include <cstring>
struct Frame {
    int w,h;
    float *input,*tmp,*output;
    std::vector<unsigned char> ref;
};
int main(int argc,char**argv) {
    if (argc!=4) return 2;
    const std::string job=argv[1],mode=argv[2];
    const bool dct=job=="dct", blur=job=="gaussian";
    if (!dct && !blur && job!="conv") return 2;
    std::ifstream data(argv[3],std::ios::binary);
    OK(cudaSetDevice(0));
    std::vector<Frame> images(24);
    float coeff[KERNEL_LENGTH];
    srand(200);
    for(float &v:coeff) v=float(rand()%16);
    setConvolutionKernel(coeff);
    for (auto &f:images) {
        data.read((char*)&f.w,4);data.read((char*)&f.h,4);
        const int w=f.w,h=f.h,n=w*h;
        if (!data || !((w==768&&h==512)||(w==512&&h==768))) return 3;
        std::vector<byte> gray(n),rgba(4*n);
        data.read((char*)gray.data(),n); data.read((char*)rgba.data(),4*n);
        if (!data) return 3;
        std::vector<float> pixels(n);
        for (int j=0;j<n;j++) pixels[j]=float(gray[j])-(dct?128.f:0.f);
        for (auto p:{&f.input,&f.tmp,&f.output}) OK(cudaMalloc(p,n*4));
        OK(cudaMemcpy(f.input,blur?(void*)rgba.data():(void*)pixels.data(),n*4,cudaMemcpyHostToDevice));
        if (mode=="time") {
            f.ref.resize(dct?n:n*4);
            if (dct) {
                WrapperCUDA2(gray.data(),f.ref.data(),w,{w,h});
            } else {
                if (blur) gaussianFilterRGBA((uint*)f.input,(uint*)f.output,(uint*)f.tmp,w,h,10.f,0,64);
                else {convolutionRowsGPU(f.tmp,f.input,w,h); convolutionColumnsGPU(f.output,f.tmp,w,h);}
                OK(cudaMemcpy(f.ref.data(),f.output,n*4,cudaMemcpyDeviceToHost));
            }
        }
    }
    OK(cudaDeviceSynchronize());
    std::vector<Task> tasks;
    // Same coefficients as the upstream recursive Gaussian (sigma 10, order 0).
    const float alpha=1.695f/10.f,ema=std::exp(-alpha),ema2=std::exp(-2*alpha);
    const float b1=-2*ema,b2=ema2,k=(1-ema)*(1-ema)/(1+2*alpha*ema-ema2);
    const float a0=k,a1=k*(alpha-1)*ema,a2=k*(alpha+1)*ema,a3=-k*ema2;
    const float cp=(a0+a1)/(1+b1+b2),cn=(a2+a3)/(1+b1+b2);
    for(int stage=0;stage<(dct?3:blur?4:2);stage++) for(int i=0;i<24;i++) {
        const Frame &f=images[i];
        int w=f.w,h=f.h;
        auto in=f.input,tmp=f.tmp,out=f.output;
        std::vector<int> pred;
        if (stage) pred.push_back((stage-1)*24+i);
        tasks.push_back({pred,[=](cudaStream_t s) {
            if (dct) {
                dim3 grid(w/KER2_BLOCK_WIDTH,h/KER2_BLOCK_HEIGHT);
                dim3 block(8,KER2_BLOCK_WIDTH/8,KER2_BLOCK_HEIGHT/8);
                if(stage==0) CUDAkernel2DCT<<<grid,block,0,s>>>(tmp,in,w);
                if(stage==1) CUDAkernelQuantizationFloat<<<dim3(w/8,h/8),dim3(8,8),0,s>>>(tmp,w);
                if(stage==2) CUDAkernel2IDCT<<<grid,block,0,s>>>(out,tmp,w);
            } else if (blur) {
                int a=stage<2?w:h,b=stage<2?h:w;
                if(stage%2==0) d_recursiveGaussian_rgba<<<iDivUp(a,64),64,0,s>>>(
                    (uint*)(stage==0?in:out),(uint*)tmp,a,b,a0,a1,a2,a3,b1,b2,cp,cn);
                else d_transpose<<<dim3(iDivUp(a,BLOCK_DIM),iDivUp(b,BLOCK_DIM)),
                        dim3(BLOCK_DIM,BLOCK_DIM),0,s>>>((uint*)out,(uint*)tmp,a,b);
            } else {
                if(stage==0) convolutionRowsKernel<<<dim3(w/(ROWS_RESULT_STEPS*ROWS_BLOCKDIM_X),h/ROWS_BLOCKDIM_Y),
                    dim3(ROWS_BLOCKDIM_X,ROWS_BLOCKDIM_Y),0,s>>>(tmp,in,w,h,w);
                else convolutionColumnsKernel<<<dim3(w/COLUMNS_BLOCKDIM_X,h/(COLUMNS_RESULT_STEPS*COLUMNS_BLOCKDIM_Y)),
                    dim3(COLUMNS_BLOCKDIM_X,COLUMNS_BLOCKDIM_Y),0,s>>>(out,tmp,w,h,w);
            }
        }});
    }
    auto verify=[&]() {
        for(auto &f:images) {
            int n=f.w*f.h;
            std::vector<float> result(n);
            OK(cudaMemcpy(result.data(),f.output,n*4,cudaMemcpyDeviceToHost));
            if(dct) {
                std::vector<byte> bytes(n);
                AddFloatPlane(128.f,result.data(),f.w,{f.w,f.h});
                CopyFloat2Byte(result.data(),f.w,bytes.data(),f.w,{f.w,f.h});
                if(bytes!=f.ref) throw std::runtime_error("DCT byte mismatch");
            } else if(memcmp(f.ref.data(),result.data(),n*4))
                throw std::runtime_error("GPU output mismatch");
        }
    };
    auto reset=[&](){for(auto &f:images) {
        OK(cudaMemset(f.output,0xff,f.w*f.h*4)); OK(cudaMemset(f.tmp,0xff,f.w*f.h*4));
    }};
    evaluate(job,mode,tasks,verify,reset);
    for(auto &f:images) for(auto p:{f.input,f.tmp,f.output}) OK(cudaFree(p));
}
