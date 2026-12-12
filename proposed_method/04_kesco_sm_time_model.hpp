#pragma once

#include <algorithm>
#include <array>
#include <optional>
#include <stdexcept>

/*
 * Per-kernel median execution times measured by
 * benchmarks/kesco_sm_scaling_benchmark/run.sh.
 *
 * Every curve is ordered by SM count: 8, 16, ..., 64. Repeated instances of
 * the same kernel (Black-Scholes tiles and HITS iterations) are represented by
 * the median across those task IDs. Values are milliseconds and correspond to
 * the fixed benchmark inputs and launch configurations in
 * benchmarks/common/kesco_benchmark_kernels.cuh.
 * HITS uses 50 million rows with degree 12; image processing uses 16,000^2
 * pixels. The remaining workloads retain their existing fixed inputs.
 */
namespace kesco_sm_time_model {

using Curve = std::array<double, 8>;

inline constexpr Curve kVectorSquare[] = {
    {32.0314884, 32.0274715, 32.1832638, 32.1849747,
     32.6512470, 32.6467667, 32.6424484, 32.6399345},
    {34.7885742, 34.7899857, 34.9335670, 34.9178886,
     35.3140793, 35.3351669, 35.3176651, 35.3284492},
};

inline constexpr Curve kBlackScholes = {
    2.04760003, 1.03276801, 0.778239996, 0.525904000,
    0.525072009, 0.524495989, 0.524880022, 0.276927992,
};

inline constexpr Curve kMachineLearning[] = {
    {385.348755, 385.908722, 385.418213, 387.769226,
     385.397919, 387.686798, 385.378571, 385.341217},
    {112.910591, 71.987999, 58.6229134, 42.6519051,
     42.6819191, 42.4061127, 41.9016953, 35.3137932},
    {112.580803, 64.9129944, 55.8679695, 41.4912949,
     41.6698570, 41.4431343, 41.1469421, 33.4367027},
    {0.496544003, 0.491167992, 0.492736012, 0.492639989,
     0.494239986, 0.494688004, 0.494367987, 0.493600011},
    {0.682079971, 0.666463971, 0.668320000, 0.667295992,
     0.669856012, 0.670943975, 0.670047998, 0.669920027},
    {1.95382404, 1.69148803, 1.72316801, 1.65110397,
     1.67539203, 1.65727997, 1.64678395, 1.64844799},
    {1.76886404, 1.49008000, 1.47913599, 1.40780795,
     1.42208004, 1.41094399, 1.40480006, 1.40537596},
    {1.68899202, 1.29711997, 1.26064003, 1.25110400,
     1.25132799, 1.25212801, 1.25091195, 1.25174403},
    {1.68934405, 1.29488003, 1.25932801, 1.24870396,
     1.24995196, 1.25017595, 1.25001597, 1.24953604},
    {0.807392001, 0.796447992, 0.798976004, 0.801151991,
     0.803744018, 0.801984012, 0.799264014, 0.799583972},
};

inline constexpr Curve kHits[] = {
    {45.0723534, 43.9460144, 43.7801590, 43.6570244,
     43.8667183, 43.8260498, 43.6303368, 43.6589432},
    {45.1932487, 43.9419518, 43.7800941, 43.6491508,
     43.8689270, 43.8289909, 43.6294403, 43.6538544},
    {9.90537643, 9.90643215, 9.93603230, 9.94662380,
     10.0742722, 10.0684795, 10.0743361, 10.0722876},
    {9.90380764, 9.91059208, 9.93484783, 9.94057560,
     10.0772800, 10.0656004, 10.0750723, 10.0689917},
    {10.6854401, 10.6759043, 10.7126398, 10.7175035,
     10.8529921, 10.8483524, 10.8478718, 10.8477116},
    {10.6855040, 10.6723204, 10.7109118, 10.7060480,
     10.8496323, 10.8512316, 10.8509436, 10.8459520},
    {0.004640, 0.004448, 0.004384, 0.004448,
     0.004416, 0.004288, 0.004416, 0.004416},
};

inline constexpr Curve kImageProcessing[] = {
    {118.149635, 62.0155830, 50.0687370, 29.5970249,
     47.9352646, 47.5974083, 44.8785934, 26.6534729},
    {269.290710, 139.909119, 107.633087, 66.6358109,
     88.5589447, 90.0723190, 82.4592972, 53.4960632},
    {118.357407, 62.1462402, 50.0680008, 29.5909443,
     47.9464951, 48.0601273, 45.0072327, 26.6999359},
    {93.9227219, 50.7003212, 38.4996490, 25.9591675,
     28.6662712, 28.5053444, 28.2576008, 19.2091846},
    {93.9112320, 50.5837746, 38.5359688, 25.9447994,
     28.6680965, 28.5568962, 28.2733765, 19.2066879},
    {50.5186882, 50.5561600, 50.7454719, 50.7710419,
     51.4814720, 51.4892464, 51.4856949, 51.4904633},
    {50.5150719, 50.5436783, 50.7371826, 50.7612152,
     51.4725456, 51.4846077, 51.4749756, 51.4850883},
    {55.4761276, 55.4025612, 55.6332169, 55.6362877,
     56.6168976, 56.6152000, 56.6043510, 56.6287041},
    {56.1547852, 56.0989761, 56.3304634, 56.2973442,
     56.9594231, 56.9606094, 56.9645424, 56.9607353},
    {59.3522568, 59.2961273, 59.4853134, 59.4594879,
     60.0784302, 60.0923195, 60.0874863, 60.0811539},
    {59.3189774, 59.2558403, 59.4607353, 59.4332161,
     60.0434227, 60.0478401, 60.0546227, 60.0552330},
};

inline constexpr Curve kDeepLearning[] = {
    {90.1472321, 82.0704346, 80.3971558, 78.6731186,
     78.7451172, 78.6065292, 78.4036484, 78.3773727},
    {90.1784668, 82.0724487, 80.4044495, 78.6755829,
     78.7462082, 78.6083527, 78.4059830, 78.2465897},
    {32.1786575, 31.7999039, 31.2411518, 29.9734077,
     31.0960636, 31.1550713, 31.1086082, 31.0160637},
    {32.1582069, 31.7565441, 31.2125111, 29.9617271,
     31.0677433, 31.1264000, 31.0716801, 30.9839363},
    {17.8698883, 9.00831985, 6.93062401, 5.27539206,
     5.26854420, 5.26867199, 5.27504015, 4.60336018},
    {17.8926392, 9.02166367, 6.93142414, 5.27587223,
     5.27222395, 5.27238417, 5.26748800, 4.60486412},
    {2.27728009, 2.27654409, 2.28451204, 2.28451204,
     2.31337595, 2.31344008, 2.31171203, 2.31420803},
    {2.53996801, 2.53823996, 2.54662394, 2.54559994,
     2.57382393, 2.57283211, 2.57334399, 2.57484794},
};

inline const Curve* find_curve(const TaskSpec& task) {
  switch (task.benchmark_kind) {
    case stg::BenchmarkKind::SYNTHETIC:
    case stg::BenchmarkKind::TRANSFORMER_DECODE:
      return nullptr;
    case stg::BenchmarkKind::VECTOR_SQUARE:
      if (task.id >= 0 && task.id <= 2) {
        return &kVectorSquare[task.id == 2 ? 1 : 0];
      }
      break;
    case stg::BenchmarkKind::BLACK_SCHOLES:
      if (task.id >= 0 && task.id < 10) return &kBlackScholes;
      break;
    case stg::BenchmarkKind::MACHINE_LEARNING:
      if (task.id >= 0 && task.id < 10) return &kMachineLearning[task.id];
      break;
    case stg::BenchmarkKind::HITS:
      if (task.id >= 0 && task.id < 35) return &kHits[task.id % 7];
      break;
    case stg::BenchmarkKind::IMAGE_PROCESSING:
      if (task.id >= 0 && task.id < 11) return &kImageProcessing[task.id];
      break;
    case stg::BenchmarkKind::DEEP_LEARNING:
      if (task.id >= 0 && task.id < 8) return &kDeepLearning[task.id];
      break;
  }

  throw std::out_of_range("no measured SM-time curve for KESCO task");
}

inline std::optional<double> estimate_ms(
    const TaskSpec& task,
    int stream_sm_count
) {
  const Curve* curve = find_curve(task);
  if (curve == nullptr) return std::nullopt;

  const int effective_sm = std::clamp(
      std::min(stream_sm_count, std::max(1, task.parallel_sm_limit)),
      8,
      64
  );
  const int lower_index = (effective_sm - 8) / 8;
  const int lower_sm = 8 + lower_index * 8;
  if (effective_sm == lower_sm || lower_index == 7) {
    return curve->at(static_cast<std::size_t>(lower_index));
  }

  const int upper_index = lower_index + 1;
  const double fraction =
      static_cast<double>(effective_sm - lower_sm) / 8.0;
  const double lower_time = curve->at(static_cast<std::size_t>(lower_index));
  const double upper_time = curve->at(static_cast<std::size_t>(upper_index));
  return lower_time + fraction * (upper_time - lower_time);
}

}  // namespace kesco_sm_time_model
