// Reproduce the isolation vs. colocation comparison with the 114 SM device.
#define COPY_BENCH_LIBRARY
#include "../../copy_interference/copy.cu"
int main(int argc,char** argv){
    const bool profile=argc==2 && std::string(argv[1])=="profile";
    Bench b;
    b.init();
    if (b.plan.sm[0]!=56 || b.plan.sm[1]!=58) throw std::logic_error("expected 56+58 SM");
    std::mt19937 rng(251214);
    puts("mib,reps,mode,round,a_us,b_us,total_us,overlap_us,start_a_us,start_b_us");
    for(int size:{8,16,28}){
        std::array<Mode,4> modes={A_ONLY,B_ONLY,SERIAL,PARALLEL};
        for(auto m:modes)b.verify(m,size,32);
        fprintf(stderr,"verified size=%d all four modes\n",size);
        for(int i=-5;i<(profile?3:51);i++){
            std::shuffle(modes.begin(),modes.end(),rng);
            for(auto m:modes)b.run(m,size,32,i,profile && i>=0);
        }
    }
    b.close();
}
