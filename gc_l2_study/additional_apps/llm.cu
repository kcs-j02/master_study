#include "../joint/runner.cuh"
#include "llm_kernels.cuh"
#include "controls.cuh"
#ifdef GC_METHODS
#include "../methods/bench.cuh"
#elif defined(CACHE_SCHEDULE)
#include "../cache_schedule/bench.cuh"
#endif
int main(int argc,char **argv){
    if(argc!=4)return 1;
    std::string job=argv[1], mode=argv[2];
    constexpr int n=256, v=50257;
    int block=std::stoi(job.substr(job.find('_')+1));
    if(block!=256 && block!=512 && block!=1024)return 2;
#ifdef OPT
    if(job.rfind("opt",0)!=0)return 7;
    #define SOFTMAX softmax_forward_kernel7
    int smem=block/32*8;
#else
    if(job.rfind("llm",0)!=0)return 7;
    #define SOFTMAX softmax_forward_kernel4
    int smem=block/32*4;
#endif
    std::vector<int> rows;
    int first=std::stoi(job.substr(3));
#ifdef CACHE_SCHEDULE
#ifdef GC_METHODS
    if(first==301)rows={96,96,64};
    else if(first==302)rows={160,64,32};
    else if(first==401)rows={112,64,48,32};
    else if(first==402)rows={128,64,32,32};
    else if(first==501)rows={96,64,48,32,16};
    else if(first==502)rows={128,48,32,32,16};
    else
#endif
    if(first==3)rows={128,64,64};
    else if(first==5)rows={64,64,64,32,32};
    else
#endif
    if(first==64)rows={64,64,64,64};
    else if(first>0&&first<n)rows={first,n-first};
    else return 3;
    std::ifstream file(argv[3],std::ios::binary);
    int header[256],targets[n];
    std::vector<float> x(n*v);
    float loss;
    file.read((char*)header,sizeof(header));file.seekg(4*n,std::ios::cur);
    file.read((char*)targets,sizeof(targets));file.read((char*)x.data(),4*x.size());
    file.read((char*)&loss,4);
    if(!file||header[0]!=20240327||header[1]!=2||header[2]!=4||header[3]!=64)return 4;
    OK(cudaSetDevice(0));
    float *in,*out,*losses;int *y;
    OK(cudaMalloc(&in,n*v*4));OK(cudaMalloc(&out,n*v*4));
    OK(cudaMalloc(&losses,n*4));OK(cudaMalloc(&y,n*4));
    OK(cudaMemcpy(in,x.data(),4*n*v,cudaMemcpyHostToDevice));
    OK(cudaMemcpy(y,targets,4*n,cudaMemcpyHostToDevice));
    std::vector<Task> tasks;
    int offset=0;
    for(int size:rows){
        tasks.push_back({{},[=](cudaStream_t s){
            SOFTMAX<<<size,block,smem,s>>>(out+offset*v,in+offset*v,size,v);
        }});
        offset+=size;
    }
    offset=0;int id=0;
    for(int size:rows){
        tasks.push_back({{id++},[=](cudaStream_t s){
            crossentropy_forward_kernel1<<<1,256,0,s>>>(losses+offset,out+offset*v,y+offset,1,size,v);
        }});
        offset+=size;
    }
    std::vector<float> gold(n*v),ref(n);
    if(mode=="time"){
        int active=0;cudaDeviceProp prop;
        OK(cudaGetDeviceProperties(&prop,0));
        OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&active,SOFTMAX,block,smem));
        std::cerr<<"max_blocks_per_SM="<<active<<" L2_bytes="<<prop.l2CacheSize<<" device="<<prop.name<<"\n";
        SOFTMAX<<<n,block,smem>>>(out,in,n,v);
        crossentropy_forward_kernel1<<<1,256>>>(losses,out,y,4,64,v);
        OK(cudaMemcpy(gold.data(),out,4*n*v,cudaMemcpyDeviceToHost));
        OK(cudaMemcpy(ref.data(),losses,4*n,cudaMemcpyDeviceToHost));
        double total=0,err=0;
        for(int i=0;i<n;i++){
            auto p=x.data()+i*v;
            double mx=*std::max_element(p,p+v),sum=0;
            for(int j=0;j<v;j++)sum+=std::exp(p[j]-mx);
            double exact=std::log(sum)+mx-p[targets[i]];
            if(!std::isfinite(ref[i]))return 6;
            err=std::max(err,std::abs(exact-ref[i]));
            total+=ref[i];
        }
        std::cerr<<"mean="<<total/n<<" file="<<loss<<" max_loss_error="<<err<<"\n";
        if(err>0.0001 || std::abs(total/n-loss)>0.0001)return 5;
    }
    auto verify=[&](){
        std::vector<float> p(n*v),l(n);
        OK(cudaMemcpy(p.data(),out,n*v*4,cudaMemcpyDeviceToHost));
        OK(cudaMemcpy(l.data(),losses,n*4,cudaMemcpyDeviceToHost));
        if(p!=gold||l!=ref)throw std::runtime_error("incorrect probabilities or losses");
    };
    auto reset=[&](){OK(cudaMemset(out,0xff,4*n*v));OK(cudaMemset(losses,0xff,4*n));};
#ifdef CACHE_SCHEDULE
    int resident;
    OK(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident,SOFTMAX,block,smem));
    compare_gc(job,mode,tasks,rows,resident,2*v*sizeof(float),verify,reset);
#else
    if(std::getenv("SM_CONTROLS")) {
        controls(job,mode,tasks,[=](cudaStream_t s){
            SOFTMAX<<<n,block,smem,s>>>(out,in,n,v);
            crossentropy_forward_kernel1<<<1,256,0,s>>>(losses,out,y,4,64,v);
        },verify,reset);
    } else evaluate(job,mode,tasks,verify,reset);
#endif
    OK(cudaFree(in));OK(cudaFree(out));OK(cudaFree(y));OK(cudaFree(losses));
}
