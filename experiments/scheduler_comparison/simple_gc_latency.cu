#include <cuda_runtime.h>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>

void check(cudaError_t status, const char* call) {
    if (status != cudaSuccess) {
        std::fprintf(stderr, "%s: %s\n", call, cudaGetErrorString(status));
        std::exit(1);
    }
}
#define CHECK(call) check((call), #call)

constexpr int elements = 65536;
constexpr int threads = 256;
constexpr int background_blocks = 912;

__global__ void increment(int* data) {
    data[blockIdx.x * blockDim.x + threadIdx.x] += 1;
}

__global__ void background(float* out) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    float x = static_cast<float>(i);
    #pragma unroll 1
    for (int j = 0; j < 32768; ++j) x = fmaf(x, 0.99999f, 0.01f);
    out[i] = x;
}

using Clock = std::chrono::steady_clock;
double elapsed_us(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration<double, std::micro>(end - start).count();
}

int main() {
    cudaDeviceProp gpu{};
    CHECK(cudaGetDeviceProperties(&gpu, 0));
    std::fprintf(stderr, "%s, %d SM\n", gpu.name, gpu.multiProcessorCount);
    if (gpu.multiProcessorCount != 114) return 1;
    int* data;
    float* scratch;
    CHECK(cudaMalloc(&data, elements * sizeof(int)));
    CHECK(cudaMalloc(&scratch, background_blocks * threads * sizeof(float)));
    CHECK(cudaMemset(data, 0, elements * sizeof(int)));
    CHECK(cudaDeviceSynchronize());
    int expected = 0;
    std::vector<int> result(elements);
    std::puts("pair,gc,background,target_us,all_us");
    for (int pair = -5; pair < 50; ++pair) {
        for (int order = 0; order < 2; ++order) {
            bool gc = ((pair + 6 + order) % 2 == 1);
            std::array<cudaStream_t, 2> streams{};
            std::array<cudaExecutionContext_t, 2> contexts{};
            if (gc) {
                cudaDevResource all{}, parts[2]{};
                cudaDevSmResourceGroupParams groups[2]{};
                for (auto& group : groups) {
                    group.smCount = 56;
                    group.coscheduledSmCount = group.preferredCoscheduledSmCount = 2;
                }
                CHECK(cudaDeviceGetDevResource(0, &all, cudaDevResourceTypeSm));
                CHECK(cudaDevSmResourceSplit(parts, 2, &all, nullptr, 0, groups));
                for (int k = 0; k < 2; ++k) {
                    if (parts[k].sm.smCount != 56) return 1;
                    cudaDevResourceDesc_t desc{};
                    CHECK(cudaDevResourceGenerateDesc(&desc, &parts[k], 1));
                    CHECK(cudaGreenCtxCreate(&contexts[k], desc, 0, 0));
                    CHECK(cudaExecutionCtxStreamCreate(&streams[k], contexts[k], cudaStreamNonBlocking, 0));
                }
            } else {
                for (auto& s : streams) CHECK(cudaStreamCreateWithFlags(&s, cudaStreamNonBlocking));
            }
            // Prime both newly created streams before measuring either workload.
            increment<<<elements / threads, threads, 0, streams[0]>>>(data);
            background<<<background_blocks, threads, 0, streams[1]>>>(scratch);
            for (auto s : streams) CHECK(cudaStreamSynchronize(s));
            ++expected;
            for (int run = 0; run < 2; ++run) {
                bool loaded = (pair + 6 + run) % 2 == 1;
                auto batch_start = Clock::now();
                if (loaded) background<<<background_blocks, threads, 0, streams[1]>>>(scratch);
                auto target_start = Clock::now();
                increment<<<elements / threads, threads, 0, streams[0]>>>(data);
                CHECK(cudaStreamSynchronize(streams[0]));
                auto target_end = Clock::now();
                CHECK(cudaStreamSynchronize(streams[1]));
                auto batch_end = Clock::now();
                CHECK(cudaGetLastError());
                ++expected;
                CHECK(cudaMemcpy(result.data(), data, elements * sizeof(int), cudaMemcpyDeviceToHost));
                for (int x : result) if (x != expected) return 2;
                if (pair >= 0) std::printf("%d,%d,%d,%.3f,%.3f\n", pair+1, gc, loaded,
                    elapsed_us(target_start, target_end), elapsed_us(batch_start, batch_end));
            }
            for (auto s : streams) CHECK(cudaStreamDestroy(s));
            if (gc) for (auto ctx : contexts) CHECK(cudaExecutionCtxDestroy(ctx));
        }
    }
    CHECK(cudaFree(data));
    CHECK(cudaFree(scratch));
}
