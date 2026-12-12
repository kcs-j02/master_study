// Synthetic two-branch DAG executor. The scheduler never sees work iterations.
#include <cuda.h>
#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <map>
#include <random>
#include <string>
#include <utility>
#include <vector>

void check(cudaError_t e, int line) {
    if (e != cudaSuccess) {
        fprintf(stderr, "line %d: %s\n", line, cudaGetErrorString(e));
        exit(1);
    }
}
void check(CUresult e, int line) {
    if (e != CUDA_SUCCESS) {
        const char *msg = nullptr;
        cuGetErrorString(e, &msg);
        fprintf(stderr, "line %d: %s\n", line, msg ? msg : "driver error");
        exit(1);
    }
}
#define OK(expr) check((expr), __LINE__)

constexpr int N = 1 << 20;
constexpr int block = 256;
__global__ void node(float *out, const float *x, const float *y, int rounds) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    float v = x ? x[i] : 0.001f * (i & 1023);
    if (y) v += y[i];
    for (int j = 0; j < rounds; ++j)
        v = __fmaf_rn(v, 0.99997f, 0.00001f);
    out[i] = v;
}

struct Pool {
    CUgreenCtx ctx[2]{};
    cudaStream_t streams[2]{};
    unsigned sm[2]{};

    void init(CUdevice dev, const CUdevResource &full, int first) {
        if (!first) {
            for (auto &s : streams) OK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
            return;
        }
        CUdevResource part[2]{};
        unsigned groups = 1;
        OK(cuDevSmResourceSplitByCount(part, &groups, &full, part+1, 0, first));
        if (groups != 1 || !part[1].sm.smCount) exit(2);
        for (int i = 0; i < 2; ++i) {
            CUdevResourceDesc desc;
            OK(cuDevResourceGenerateDesc(&desc, &part[i], 1));
            OK(cuGreenCtxCreate(&ctx[i], desc, dev, CU_GREEN_CTX_DEFAULT_STREAM));
            OK(cuGreenCtxStreamCreate(&streams[i], ctx[i], CU_STREAM_NON_BLOCKING, 0));
            CUdevResource actual{};
            OK(cuGreenCtxGetDevResource(ctx[i], &actual, CU_DEV_RESOURCE_TYPE_SM));
            sm[i] = actual.sm.smCount;
        }
        if (sm[0] + sm[1] != full.sm.smCount) exit(3);
    }
    void close() {
        for (int i = 0; i < 2; ++i) {
            OK(cudaStreamDestroy(streams[i]));
            if (ctx[i]) OK(cuGreenCtxDestroy(ctx[i]));
        }
    }
};
struct Plan {
    std::string name, policy, stream;
    int a, b, heavy, waits, critical;
};
struct Run {
    Plan p;
    std::string split;
    Pool *pool;
};

int main() {
    OK(cudaSetDevice(0));
    CUdevice dev;
    OK(cuDeviceGet(&dev, 0));
    CUdevResource full{};
    OK(cuDeviceGetDevResource(dev, &full, CU_DEV_RESOURCE_TYPE_SM));
    const int total = full.sm.smCount;
    const int gran = std::max(1u, full.sm.smCoscheduledAlignment);
    const int minimum = std::max(full.sm.minSmPartitionSize, unsigned(gran));
    fprintf(stderr, "SMs=%d alignment=%d min=%d\n", total, gran, minimum);
    std::vector<Run> runs;
    std::map<int, Pool> pools;
    Plan p;
    int max_n = 0;
    while (std::cin >> p.name >> p.a >> p.b >> p.heavy >> p.policy >> p.waits >> p.critical >> p.stream) {
        int n = p.a + p.b + 2;
        if (p.a < 1 || p.b < 1 || n > 256 || int(p.stream.size()) != n ||
            p.stream.find_first_not_of("01") != std::string::npos) return 4;
        max_n = std::max(max_n, n);
        for (std::string mode : {"shared", "equal", "length"}) {
            // Round the smaller branch's share, independent of vertex numbering.
            double frac = mode == "equal" ? .5 : double(std::min(p.a,p.b))/(p.a+p.b);
            int first = mode == "shared" ? 0 :
                std::max(minimum, int(std::round(total * frac / gran)) * gran);
            if (!pools.count(first)) pools[first].init(dev, full, first);
            runs.push_back({p, mode, &pools.at(first)});
        }
        if (p.policy == "nimble") {
            Plan serial = p;
            serial.stream.assign(n, '0');
            serial.policy = "serial";
            serial.waits = serial.critical = 0;
            runs.push_back({serial, "shared", &pools.at(0)});
        }
    }
    if (runs.empty()) return 5;
    float *data;
    OK(cudaMalloc(&data, size_t(max_n)*N*sizeof(float)));
    cudaEvent_t start, stop, source, a_done, b_done, finish;
    OK(cudaEventCreate(&start));
    OK(cudaEventCreate(&stop));
    for (auto e : {&source,&a_done,&b_done,&finish}) OK(cudaEventCreateWithFlags(e, cudaEventDisableTiming));
    cudaStream_t timer;
    OK(cudaStreamCreateWithFlags(&timer, cudaStreamNonBlocking));

    auto execute = [&](const Run &run) {
        const Plan &p = run.p;
        const int last = p.a + p.b + 1;
        auto stream = [&](int i) {
            return run.pool->streams[(p.stream[i]-'0') ^ int(p.a > p.b)];
        };
        auto buf = [&](int i) { return data + size_t(i)*N; };
        OK(cudaEventRecord(start,timer));
        OK(cudaStreamWaitEvent(stream(0),start));
        node<<<N/block, block, 0, stream(0)>>>(buf(0), nullptr, nullptr, 256);
        OK(cudaEventRecord(source, stream(0)));
        // Launch corresponding depths alternately. Same host order for both policies.
        for (int d = 1; d <= std::max(p.a,p.b); ++d) {
            for (int branch = 0; branch < 2; ++branch) {
                const int len = branch ? p.b : p.a;
                if (d > len) continue;
                int i = (branch ? p.a : 0) + d;
                if (d == 1 && stream(i) != stream(0)) OK(cudaStreamWaitEvent(stream(i),source));
                int rounds = p.heavy && len == std::min(p.a,p.b) ? 2048 : 256;
                node<<<N/block, block, 0, stream(i)>>>(buf(i), buf(d == 1 ? 0 : i-1), nullptr, rounds);
                if (d == len) OK(cudaEventRecord(branch ? b_done : a_done, stream(i)));
            }
        }
        if (stream(p.a) != stream(last)) OK(cudaStreamWaitEvent(stream(last),a_done));
        if (stream(last-1) != stream(last)) OK(cudaStreamWaitEvent(stream(last),b_done));
        node<<<N/block, block, 0, stream(last)>>>(buf(last), buf(p.a), buf(last-1), 256);
        OK(cudaEventRecord(finish,stream(last)));
        OK(cudaStreamWaitEvent(timer,finish));
        OK(cudaEventRecord(stop,timer));
        OK(cudaEventSynchronize(stop));
        OK(cudaGetLastError());
        float ms;
        OK(cudaEventElapsedTime(&ms,start,stop));
        return ms;
    };

    std::map<std::string, std::vector<float>> golden;
    for (const auto &r : runs) if (r.p.policy == "serial") {
        execute(r);
        auto &out = golden[r.p.name];
        out.resize(N);
        OK(cudaMemcpy(out.data(), data + size_t(r.p.stream.size()-1)*N, N*sizeof(float), cudaMemcpyDeviceToHost));
    }
    for (const auto &r : runs) {
        OK(cudaMemset(data, 0xff, size_t(max_n)*N*sizeof(float)));
        OK(cudaDeviceSynchronize());
        execute(r);
        std::vector<float> out(N);
        OK(cudaMemcpy(out.data(), data + size_t(r.p.stream.size()-1)*N, N*sizeof(float), cudaMemcpyDeviceToHost));
        if (out != golden.at(r.p.name)) { fprintf(stderr, "output mismatch\n"); return 6; }
    }
    fprintf(stderr, "verified %zu configurations against serial\n", runs.size());
    std::mt19937 rng(42);
    std::cout << "trial,case,policy,split,sm_a,sm_b,sync,critical_sync,ms\n";
    for (int t = -10; t < 101; ++t) {
        std::shuffle(runs.begin(),runs.end(),rng);
        for (const auto &r : runs) {
            float ms = execute(r);
            if (t < 0) continue;
            int k = int(r.p.a > r.p.b);
            std::cout << t << ',' << r.p.name << ',' << r.p.policy << ',' << r.split << ','
                      << r.pool->sm[k] << ',' << r.pool->sm[1-k] << ',' << r.p.waits << ','
                      << r.p.critical << ',' << ms << '\n';
        }
    }
    for (auto &kv : pools) kv.second.close();
    for (auto e : {start,stop,source,a_done,b_done,finish}) OK(cudaEventDestroy(e));
    OK(cudaStreamDestroy(timer));
    OK(cudaFree(data));
}
