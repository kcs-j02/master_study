// Diagnostic build of the same Taskflow executor used for the GC comparison.
#define STG_IMAGE_DIAGNOSTIC
#include "../../proposed_method/05_green_context_execution.cuh"
#include "../../cpr_gpu/scheduler.hpp"

#include <fstream>
#include <iomanip>
#include <set>

namespace {

struct Scenario {
  std::string name;
  int first_blur;
  int wait_for_large;  // Task to hold back until task 1 finishes, or -1.
};

const std::vector<Scenario> scenarios{
    {"original", -1, -1},
    {"unsharp_first", 2, -1},
    {"large_first", 1, -1},
    {"separate", -1, 2},
    {"unsharp_first_hold_small", 2, 0},
    {"large_first_hold_small", 1, 0},
};

#ifdef STG_TRACE_BLUR_BLOCKS
void record_blurs(std::ostream& output) {
  stg::kesco::BlurBlock blocks[3][64];
  CUDA_CHECK(cudaMemcpyFromSymbol(blocks, stg::kesco::blur_blocks, sizeof(blocks)));
  const auto earlier = [](const auto& a, const auto& b) { return a.start_ns < b.start_ns; };
  const auto later = [](const auto& a, const auto& b) { return a.end_ns < b.end_ns; };
  unsigned long long origin = std::numeric_limits<unsigned long long>::max();
  for (auto& blur : blocks) {
    origin = std::min(origin, std::min_element(std::begin(blur), std::end(blur), earlier)->start_ns);
  }
  for (const auto& blur : blocks) {
    const auto start = std::min_element(std::begin(blur), std::end(blur), earlier)->start_ns;
    const auto end = std::max_element(std::begin(blur), std::end(blur), later)->end_ns;
    std::set<unsigned> sms;
    std::set<unsigned> shared_sms;
    for (const auto& block : blur) {
      if (block.end_ns <= block.start_ns) throw std::runtime_error("invalid block times");
      sms.insert(block.sm);
      for (const auto& large : blocks[1]) {
        if (large.sm == block.sm && block.start_ns < large.end_ns && large.start_ns < block.end_ns) {
          shared_sms.insert(block.sm);
        }
      }
    }
    output << ',' << (start - origin) / 1e6 << ',' << (end - origin) / 1e6
           << ',' << sms.size() << ',' << shared_sms.size();
  }
  // Compare slowest blocks on the same launch. The hold-small conditions
  // exclude a third blur from the interval being tested.
  double shared_max = 0;
  double alone_max = 0;
  for (const auto& large : blocks[1]) {
    const bool overlaps = std::any_of(std::begin(blocks[2]), std::end(blocks[2]),
        [&](const auto& other) {
          return large.sm == other.sm && large.start_ns < other.end_ns &&
                 other.start_ns < large.end_ns;
        });
    double& longest = overlaps ? shared_max : alone_max;
    longest = std::max(longest, (large.end_ns - large.start_ns) / 1e6);
  }
  output << ',';
  if (shared_max > 0) output << shared_max;
  output << ',';
  if (alone_max > 0) output << alone_max;
}
#endif

void measure(const std::vector<TaskSpec>& original, const StreamScheduleResult& schedule,
             const std::vector<int>& allocation, const Scenario& scenario,
             bool shared, std::ostream& output) {
  auto tasks = original;
  GreenContextExecutionOptions options;
  options.disable_green_context = shared;
  options.first_blur = scenario.first_blur;
  if (scenario.wait_for_large >= 0) tasks.at(scenario.wait_for_large).preds.push_back(1);
  const auto result = execute_with_green_context(tasks, schedule, allocation, options);
  output << scenario.name << ',' << (shared ? "shared" : "partitioned")
         << ',' << result.gpu_kernel_ms;
  const double origin = result.task_end_ms.at(10) - result.gpu_kernel_ms;
  for (int id = 0; id < 11; ++id) output << ',' << result.task_end_ms.at(id) - origin;
#ifdef STG_TRACE_BLUR_BLOCKS
  record_blurs(output);
#endif
  output << '\n';
}

}  // namespace

int main(int argc, char** argv) {
  try {
    if (argc != 5) throw std::invalid_argument("usage: diagnose_image_gc IMAGE_STG SCENARIO MODE OUTPUT_CSV");
    const auto analysis = analyze_stg(argv[1]);
    const auto& tasks = analysis.tasks;
    if (tasks.size() != 11) throw std::invalid_argument("expected 11 image tasks");
    for (int id = 0; id < 11; ++id) {
      if (tasks.at(id).id != id || tasks.at(id).benchmark_kind != stg::BenchmarkKind::IMAGE_PROCESSING)
        throw std::invalid_argument("expected image tasks in ID order");
    }
    const auto decision = scheduler_comparison::search_dag_structure(
        tasks, kMaximumConfiguredStreamCount, scheduler_comparison::Algorithm::DagStructure);
    if (decision.sm_counts != std::vector<int>{42, 40, 32})
      throw std::runtime_error("the reference SM allocation has changed");
    const std::string mode = argv[3];
    if (mode != "shared" && mode != "partitioned") throw std::invalid_argument("invalid mode");
    const auto scenario = std::find_if(scenarios.begin(), scenarios.end(),
        [&](const Scenario& s) { return s.name == argv[2]; });
    if (scenario == scenarios.end()) throw std::invalid_argument("unknown scenario");
    std::ofstream output(argv[4]);
    output.exceptions(std::ios::failbit | std::ios::badbit);
    output << std::fixed << std::setprecision(6) << "scenario,mode,gpu_ms";
    for (int id = 0; id < 11; ++id) output << ",end_" << id << "_ms";
#ifdef STG_TRACE_BLUR_BLOCKS
    for (int id = 0; id < 3; ++id) {
      output << ",first_block_" << id << "_ms,last_block_" << id << "_ms,sm_count_" << id
             << ",sm_overlap_with_large_" << id;
    }
    output << ",large_max_with_task2_ms,large_max_without_task2_ms";
#endif
    output << '\n';
    measure(tasks, decision.schedule, decision.sm_counts, *scenario, mode == "shared", output);
    output.flush();
    return EXIT_SUCCESS;
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return EXIT_FAILURE;
  }
}
