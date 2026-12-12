// Isolate the initial two kernels for Nsight Compute application range replay.
// The SM configuration and input match diagnose_image_gc.cu.
#include "../../proposed_method/05_green_context_execution.cuh"
#include "../../cpr_gpu/scheduler.hpp"

#include <cuda_profiler_api.h>
#include <array>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
  try {
    if (argc != 4 && argc != 6)
      throw std::invalid_argument("usage: profile_blur_pair IMAGE_STG FIRST_TASK MODE [common|separate parallel|serial]");
    const std::string input = argc == 6 ? argv[4] : "common";
    const std::string execution = argc == 6 ? argv[5] : "parallel";
    if ((input != "common" && input != "separate") ||
        (execution != "parallel" && execution != "serial"))
      throw std::invalid_argument("invalid input or execution condition");
    const auto analysis = analyze_stg(argv[1]);
    const auto& tasks = analysis.tasks;
    const int first = std::stoi(argv[2]);
    const std::string mode = argv[3];
    if ((first != 1 && first != 2) || (mode != "shared" && mode != "partitioned") ||
        tasks.size() != 11 || tasks[0].benchmark_kind != stg::BenchmarkKind::IMAGE_PROCESSING) {
      throw std::invalid_argument("expected image_processing, ID 1 or 2, shared or partitioned");
    }
    const auto decision = scheduler_comparison::search_dag_structure(
        tasks, kMaximumConfiguredStreamCount, scheduler_comparison::Algorithm::DagStructure);
    if (decision.sm_counts != std::vector<int>{42, 40, 32}) {
      throw std::runtime_error("the reference allocation has changed");
    }
    auto workspace = stg::kesco::create_workspace(stg::BenchmarkKind::IMAGE_PROCESSING);
    if (!tasks[1].preds.empty() || !tasks[2].preds.empty() ||
        decision.schedule.task_stream.at(1) == decision.schedule.task_stream.at(2))
      throw std::runtime_error("expected independent roots on distinct streams");
    // f[1] is unused until the final merge. Keep the pixels identical and
    // change only the input address used by the 5x5 kernel.
    const auto original_input = workspace.f[0];
    if (input == "separate") {
      CUDA_CHECK(cudaMemcpy(workspace.f[1], original_input,
                            sizeof(float) * workspace.n * workspace.n, cudaMemcpyDeviceToDevice));
    }
    auto resources = mode == "shared"
        ? create_normal_stream_resources(3, kSchedulingReferenceSmCount)
        : create_green_context_resources(decision.sm_counts);
    std::array<cudaEvent_t, 3> start{}, stop{};
    for (int id : {1, 2}) {
      CUDA_CHECK(cudaEventCreate(&start[id]));
      CUDA_CHECK(cudaEventCreate(&stop[id]));
    }

    CUDA_CHECK(cudaDeviceSynchronize());
    CUDA_CHECK(cudaProfilerStart());
    for (int id : {first, 3 - first}) {
      const auto stream = resources.streams.at(decision.schedule.task_stream.at(id));
      if (execution == "serial" && id != first)
        CUDA_CHECK(cudaStreamWaitEvent(stream, stop[first], 0));
      workspace.f[0] = (input == "separate" && id == 1) ? workspace.f[1] : original_input;
      CUDA_CHECK(cudaEventRecord(start[id], stream));
      stg::kesco::launch(tasks.at(id), workspace, stream);
      CUDA_CHECK(cudaEventRecord(stop[id], stream));
    }
    CUDA_CHECK(cudaDeviceSynchronize());
    CUDA_CHECK(cudaProfilerStop());
    workspace.f[0] = original_input;

    for (int id : {1, 2}) {
      float begin_ms, end_ms;
      CUDA_CHECK(cudaEventElapsedTime(&begin_ms, start[first], start[id]));
      CUDA_CHECK(cudaEventElapsedTime(&end_ms, start[first], stop[id]));
      std::cout << "blur " << id << " " << begin_ms << " " << end_ms << '\n';
    }
    for (int id : {1, 2}) {
      CUDA_CHECK(cudaEventDestroy(start[id]));
      CUDA_CHECK(cudaEventDestroy(stop[id]));
    }
    destroy_runtime_resources(resources);
    stg::kesco::destroy_workspace(workspace);
    return 0;
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
