#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "../../proposed_method/01_task_graph_analysis.hpp"
#include "../../proposed_method/05_green_context_execution.cuh"
#include "../../cpr_gpu/scheduler.hpp"

namespace {

std::string format_counts(const std::vector<int>& counts) {
  std::ostringstream output;
  output << '[';
  for (std::size_t index = 0; index < counts.size(); ++index) {
    if (index != 0) output << ',';
    output << counts[index];
  }
  output << ']';
  return output.str();
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cerr << "Usage: scheduler_comparison input.stg\n";
    return 1;
  }
  try {
    const char* configured = std::getenv("STG_SCHEDULER_ALGORITHM");
    const auto algorithm = scheduler_comparison::parse_algorithm(
        configured == nullptr ? "heft_gpu" : configured);
    const auto total_start = std::chrono::steady_clock::now();
    const StgAnalysisResult analysis = analyze_stg(argv[1]);
    const auto search_start = std::chrono::steady_clock::now();
    const bool unit_slots = algorithm == scheduler_comparison::Algorithm::Hlfnet ||
                            algorithm == scheduler_comparison::Algorithm::Scfnet;
    const auto decision = algorithm == scheduler_comparison::Algorithm::Cpr
        ? scheduler_comparison::search_cpr(
              analysis.tasks, kMaximumConfiguredStreamCount)
        : unit_slots || algorithm == scheduler_comparison::Algorithm::DagStructure
        ? scheduler_comparison::search_dag_structure(
              analysis.tasks, kMaximumConfiguredStreamCount, algorithm)
        : scheduler_comparison::search_exhaustive_configurations(
              analysis.tasks, algorithm);
    const auto search_end = std::chrono::steady_clock::now();
    const bool disable_gc = std::getenv("STG_SCHEDULER_DISABLE_GC") != nullptr;
    const auto execution = execute_with_green_context(
        analysis.tasks, decision.schedule, decision.sm_counts,
        GreenContextExecutionOptions{disable_gc, 1, kSchedulingReferenceSmCount});
    const auto total_end = std::chrono::steady_clock::now();
    const double search_ms =
        std::chrono::duration<double, std::milli>(search_end - search_start)
            .count();
    const double total_ms =
        std::chrono::duration<double, std::milli>(total_end - total_start)
            .count();

    std::cout << std::setprecision(12);
    std::cout << "scheduler_algorithm: "
              << scheduler_comparison::algorithm_name(algorithm) << '\n';
    std::cout << "scheduler_adaptation: single_gpu_zero_communication\n";
    std::cout << "partition_enabled: " << (disable_gc ? "no" : "yes") << '\n';
    const char* search_space =
        algorithm == scheduler_comparison::Algorithm::Cpr
            ? "streams_1_to_5_critical_path_8sm_transfers"
            : unit_slots
            ? "dag_width_unit_slot_assignment_structural_sm_allocation"
            : algorithm == scheduler_comparison::Algorithm::DagStructure
            ? "dag_width_task_assignment_structural_sm_allocation"
            : "streams_1_to_5_all_feasible_8sm_allocations";
    std::cout << "scheduler_search_space: " << search_space << '\n';
    std::cout << "scheduler_evaluated_configurations: "
              << decision.evaluated_configurations << '\n';
    std::cout << "selected_stream_count: " << decision.sm_counts.size() << '\n';
    std::cout << "selected_sm_counts: " << format_counts(decision.sm_counts)
              << '\n';
    if (decision.uses_time_estimates) {
      std::cout << "estimated_makespan: " << decision.estimated_makespan << '\n';
    } else {
      std::cout << "estimated_makespan: not_computed\n";
    }
    std::cout << "scheduler_search_ms: " << search_ms << '\n';
    std::cout << "gpu_submit_wait_ms: " << execution.gpu_submit_wait_ms << '\n';
    std::cout << "gpu_kernel_ms: " << execution.gpu_kernel_ms << '\n';
    std::cout << "total_ms: " << total_ms << '\n';
  } catch (const std::exception& error) {
    std::cerr << "exception: " << error.what() << '\n';
    return 1;
  }
  return 0;
}
