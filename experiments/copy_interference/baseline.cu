// Reuse the exact copy kernel, arrays, event gate and timings of the original experiment.
#define COPY_BENCH_LIBRARY
#include "copy.cu"

int main(int argc,char** argv){
    const bool profile=argc==2 && std::string(argv[1])=="profile";
    Bench b;
    b.init();
    Plan split=b.plan;
    CUdevice dev; CUdevResource full{};
    OK(cuDeviceGet(&dev,0));OK(cuDeviceGetDevResource(dev,&full,CU_DEV_RESOURCE_TYPE_SM));
    if(full.sm.smCount!=114 || split.sm[0]!=56 || split.sm[1]!=58)
        throw std::runtime_error("unexpected GPU or split");
    // kind=1 creates ordinary nonblocking streams. No GC attached to either stream.
    Plan regular{"ordinary",1};
    regular.init(dev,full);
    regular.sm[0]=regular.sm[1]=full.sm.smCount;
    Plan matched=split;
    // Bench::launch uses plan.sm as the GRID size. The GC streams keep the 56/58 SM split.
    matched.sm[0]=matched.sm[1]=full.sm.smCount;
    struct Test{const char* label;Plan plan;Mode mode;};
    std::vector<Test> tests={
        {"plain",regular,SERIAL},{"plain",regular,PARALLEL},
        {"gc",split,SERIAL},{"gc",split,PARALLEL},
        {"gc_grid114",matched,SERIAL},{"gc_grid114",matched,PARALLEL}};
    std::mt19937 rng(1847);
    puts("config,blocks_a,blocks_b,mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
    for(int size:{8,12,14,16,20,24,26,28,32}){
        for(auto& test:tests){
            b.plan=test.plan;
            b.verify(test.mode,size,32);
        }
        fprintf(stderr,"verified size=%d both outputs in all six conditions\n",size);
        for(int r=-5;r<(profile?3:51);++r){
            std::shuffle(tests.begin(),tests.end(),rng);
            for(auto& test:tests){
                b.plan=test.plan;
                if(r>=0)printf("%s,%u,%u,",test.label,b.plan.sm[0],b.plan.sm[1]);
                b.run(test.mode,size,32,r,profile && r>=0);
            }
        }
    }
    regular.close();
    b.plan=split;
    b.close();
}
