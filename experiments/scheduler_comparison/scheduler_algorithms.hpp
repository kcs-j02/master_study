#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <functional>
#include <limits>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include "../../proposed_method/01_task_graph_analysis.hpp"
#include "../../proposed_method/03_stream_scheduling.hpp"
#include "../../proposed_method/04_execution_configuration_selection.hpp"

namespace scheduler_comparison {

enum class Algorithm { Heft, Peft, Cpop, Cpr, DagStructure, Hlfnet, Scfnet };

inline const char* algorithm_name(Algorithm algorithm) {
  switch (algorithm) {
    case Algorithm::Heft: return "heft_gpu";
    case Algorithm::Peft: return "peft_gpu";
    case Algorithm::Cpop: return "cpop_gpu";
    case Algorithm::Cpr: return "cpr_gpu";
    case Algorithm::DagStructure: return "dag_structure_gpu";
    case Algorithm::Hlfnet: return "hlfnet_gpu";
    case Algorithm::Scfnet: return "scfnet_gpu";
  }
  throw std::logic_error("unknown scheduler algorithm");
}

inline Algorithm parse_algorithm(const std::string& value) {
  if (value == "heft_gpu") return Algorithm::Heft;
  if (value == "peft_gpu") return Algorithm::Peft;
  if (value == "cpop_gpu") return Algorithm::Cpop;
  if (value == "cpr_gpu") return Algorithm::Cpr;
  if (value == "dag_structure_gpu") return Algorithm::DagStructure;
  if (value == "hlfnet_gpu") return Algorithm::Hlfnet;
  if (value == "scfnet_gpu") return Algorithm::Scfnet;
  throw std::invalid_argument("unknown scheduler algorithm: " + value);
}

struct GraphData {
  std::unordered_map<int, const TaskSpec*> task;
  std::unordered_map<int, std::vector<int>> successors;
};

inline GraphData make_graph(const std::vector<TaskSpec>& tasks) {
  GraphData graph;
  for (const auto& task : tasks) {
    graph.task.emplace(task.id, &task);
    graph.successors.emplace(task.id, std::vector<int>{});
  }
  for (const auto& task : tasks) {
    for (const int predecessor : task.preds) {
      graph.successors.at(predecessor).push_back(task.id);
    }
  }
  return graph;
}

inline double duration(
    const TaskSpec& task, int stream, const std::vector<int>& sm_counts) {
  return estimate_task_proc_time_on_stream(
      task, sm_counts.at(static_cast<std::size_t>(stream)),
      kSchedulingReferenceSmCount);
}

inline double average_duration(
    const TaskSpec& task, const std::vector<int>& sm_counts) {
  double total = 0.0;
  for (int stream = 0; stream < static_cast<int>(sm_counts.size()); ++stream) {
    total += duration(task, stream, sm_counts);
  }
  return total / static_cast<double>(sm_counts.size());
}

inline std::unordered_map<int, double> upward_ranks(
    const std::vector<TaskSpec>& tasks, const GraphData& graph,
    const std::vector<int>& sm_counts) {
  std::unordered_map<int, double> rank;
  std::unordered_set<int> active;
  std::function<double(int)> visit = [&](int task_id) {
    if (const auto found = rank.find(task_id); found != rank.end()) {
      return found->second;
    }
    if (!active.insert(task_id).second) {
      throw std::invalid_argument("cycle while computing upward rank");
    }
    double successor_max = 0.0;
    for (const int successor : graph.successors.at(task_id)) {
      successor_max = std::max(successor_max, visit(successor));
    }
    active.erase(task_id);
    const double value =
        average_duration(*graph.task.at(task_id), sm_counts) + successor_max;
    rank.emplace(task_id, value);
    return value;
  };
  for (const auto& task : tasks) visit(task.id);
  return rank;
}

using CostTable = std::unordered_map<int, std::vector<double>>;

inline CostTable optimistic_cost_table(
    const std::vector<TaskSpec>& tasks, const GraphData& graph,
    const std::vector<int>& sm_counts) {
  const int stream_count = static_cast<int>(sm_counts.size());
  CostTable table;
  std::unordered_set<int> active;
  std::function<const std::vector<double>&(int)> visit = [&](int task_id)
      -> const std::vector<double>& {
    if (const auto found = table.find(task_id); found != table.end()) {
      return found->second;
    }
    if (!active.insert(task_id).second) {
      throw std::invalid_argument("cycle while computing PEFT OCT");
    }
    std::vector<double> values(static_cast<std::size_t>(stream_count), 0.0);
    for (const int successor : graph.successors.at(task_id)) {
      const auto& child_cost = visit(successor);
      for (int current = 0; current < stream_count; ++current) {
        double optimistic = std::numeric_limits<double>::infinity();
        for (int next = 0; next < stream_count; ++next) {
          // Inter-stream data remain in the same GPU memory; communication
          // cost is therefore zero for every stream pair.
          optimistic = std::min(
              optimistic,
              child_cost.at(static_cast<std::size_t>(next)) +
                  duration(*graph.task.at(successor), next, sm_counts));
        }
        values.at(static_cast<std::size_t>(current)) = std::max(
            values.at(static_cast<std::size_t>(current)), optimistic);
      }
    }
    active.erase(task_id);
    return table.emplace(task_id, std::move(values)).first->second;
  };
  for (const auto& task : tasks) visit(task.id);
  return table;
}

inline std::unordered_map<int, double> cpop_priorities(
    const std::vector<TaskSpec>& tasks, const GraphData& graph,
    const std::vector<int>& sm_counts,
    const std::unordered_map<int, double>& upward) {
  std::unordered_map<int, int> remaining;
  std::unordered_map<int, double> downward;
  std::vector<int> ready;
  for (const auto& task : tasks) {
    remaining.emplace(task.id, static_cast<int>(task.preds.size()));
    if (task.preds.empty()) {
      downward.emplace(task.id, 0.0);
      ready.push_back(task.id);
    }
  }
  while (!ready.empty()) {
    const int task_id = ready.back();
    ready.pop_back();
    for (const int successor : graph.successors.at(task_id)) {
      const double candidate = downward.at(task_id) +
          average_duration(*graph.task.at(task_id), sm_counts);
      auto [position, inserted] = downward.emplace(successor, candidate);
      if (!inserted) position->second = std::max(position->second, candidate);
      if (--remaining.at(successor) == 0) ready.push_back(successor);
    }
  }
  if (downward.size() != tasks.size()) {
    throw std::invalid_argument("cycle while computing CPOP downward rank");
  }
  std::unordered_map<int, double> priority;
  for (const auto& task : tasks) {
    priority.emplace(task.id, upward.at(task.id) + downward.at(task.id));
  }
  return priority;
}

inline std::vector<int> critical_path(
    const std::vector<TaskSpec>& tasks, const GraphData& graph,
    const std::unordered_map<int, double>& upward) {
  int current = -1;
  double best = -1.0;
  for (const auto& task : tasks) {
    if (task.preds.empty() &&
        (upward.at(task.id) > best ||
         (upward.at(task.id) == best && task.id < current))) {
      current = task.id;
      best = upward.at(task.id);
    }
  }
  if (current < 0) throw std::invalid_argument("CPOP has no entry task");
  std::vector<int> path;
  while (true) {
    path.push_back(current);
    const auto& successors = graph.successors.at(current);
    if (successors.empty()) break;
    current = *std::max_element(
        successors.begin(), successors.end(), [&](int left, int right) {
          const double lhs = upward.at(left);
          const double rhs = upward.at(right);
          return lhs != rhs ? lhs < rhs : left > right;
        });
  }
  return path;
}

inline StreamScheduleResult schedule(
    const std::vector<TaskSpec>& tasks, const std::vector<int>& sm_counts,
    Algorithm algorithm) {
  const int stream_count = static_cast<int>(sm_counts.size());
  const GraphData graph = make_graph(tasks);
  const auto upward = upward_ranks(tasks, graph, sm_counts);
  CostTable oct;
  std::unordered_map<int, double> priority = upward;
  std::unordered_set<int> critical;
  int critical_stream = -1;

  if (algorithm == Algorithm::Peft) {
    oct = optimistic_cost_table(tasks, graph, sm_counts);
    for (const auto& task : tasks) {
      double sum = 0.0;
      for (const double value : oct.at(task.id)) sum += value;
      priority.at(task.id) = sum / static_cast<double>(stream_count);
    }
  } else if (algorithm == Algorithm::Cpop) {
    priority = cpop_priorities(tasks, graph, sm_counts, upward);
    const auto path = critical_path(tasks, graph, upward);
    critical.insert(path.begin(), path.end());
    double best_cost = std::numeric_limits<double>::infinity();
    for (int stream = 0; stream < stream_count; ++stream) {
      double cost = 0.0;
      for (const int task_id : path) {
        cost += duration(*graph.task.at(task_id), stream, sm_counts);
      }
      if (cost < best_cost) {
        best_cost = cost;
        critical_stream = stream;
      }
    }
  }

  std::unordered_map<int, int> remaining;
  std::vector<int> ready;
  for (const auto& task : tasks) {
    remaining.emplace(task.id, static_cast<int>(task.preds.size()));
    if (task.preds.empty()) ready.push_back(task.id);
  }
  std::vector<std::vector<ScheduledInterval>> intervals(
      static_cast<std::size_t>(stream_count));
  StreamScheduleResult result;
  result.stream_count = stream_count;
  constexpr double epsilon = 1.0e-12;

  while (!ready.empty()) {
    const auto selected = std::max_element(
        ready.begin(), ready.end(), [&](int left, int right) {
          const double lhs = priority.at(left);
          const double rhs = priority.at(right);
          return std::abs(lhs - rhs) > epsilon ? lhs < rhs : left > right;
        });
    const int task_id = *selected;
    ready.erase(selected);
    const TaskSpec& task = *graph.task.at(task_id);
    double dependency_ready = 0.0;
    for (const int predecessor : task.preds) {
      dependency_ready = std::max(
          dependency_ready, result.task_finish_time.at(predecessor));
    }

    int best_stream = -1;
    double best_start = 0.0;
    double best_finish = 0.0;
    double best_score = std::numeric_limits<double>::infinity();
    for (int stream = 0; stream < stream_count; ++stream) {
      if (algorithm == Algorithm::Cpop && critical.count(task_id) != 0 &&
          stream != critical_stream) {
        continue;
      }
      const double task_duration = duration(task, stream, sm_counts);
      const double start = find_earliest_insertion_start(
          intervals.at(static_cast<std::size_t>(stream)), dependency_ready,
          task_duration);
      const double finish = start + task_duration;
      const double score = finish +
          (algorithm == Algorithm::Peft
               ? oct.at(task_id).at(static_cast<std::size_t>(stream))
               : 0.0);
      if (score < best_score - epsilon ||
          (std::abs(score - best_score) <= epsilon &&
           (best_stream < 0 || finish < best_finish - epsilon ||
            (std::abs(finish - best_finish) <= epsilon &&
             (start < best_start - epsilon ||
              (std::abs(start - best_start) <= epsilon &&
               stream < best_stream)))))) {
        best_stream = stream;
        best_start = start;
        best_finish = finish;
        best_score = score;
      }
    }
    if (best_stream < 0) throw std::runtime_error("no stream selected");
    insert_scheduled_interval(
        intervals.at(static_cast<std::size_t>(best_stream)),
        ScheduledInterval{best_start, best_finish, task_id});
    result.task_stream.emplace(task_id, best_stream);
    result.task_start_time.emplace(task_id, best_start);
    result.task_finish_time.emplace(task_id, best_finish);
    result.makespan = std::max(result.makespan, best_finish);
    for (const int successor : graph.successors.at(task_id)) {
      if (--remaining.at(successor) == 0) ready.push_back(successor);
    }
  }
  if (result.task_stream.size() != tasks.size()) {
    throw std::invalid_argument("scheduler did not place every task");
  }
  return result;
}

inline constexpr int sm_unit = 8;
inline constexpr int primary_remainder = 2;
inline constexpr double makespan_epsilon = 1.0e-12;

inline std::vector<std::vector<int>> feasible_sm_allocations(int stream_count) {
  if (stream_count == 1) return {{kSchedulingReferenceSmCount}};
  constexpr int unit = sm_unit;
  const int chunks =
      (kSchedulingReferenceSmCount - primary_remainder - stream_count * unit) /
      unit;
  std::vector<std::vector<int>> result;
  std::vector<int> counts(static_cast<std::size_t>(stream_count), unit);
  counts.front() += primary_remainder;
  std::function<void(int, int)> enumerate = [&](int stream, int remaining_chunks) {
    if (stream == stream_count - 1) {
      counts.at(static_cast<std::size_t>(stream)) =
          unit * (1 + remaining_chunks);
      result.push_back(counts);
      counts.at(static_cast<std::size_t>(stream)) = unit;
      return;
    }
    const int base = stream == 0 ? unit + primary_remainder : unit;
    for (int assigned = 0; assigned <= remaining_chunks; ++assigned) {
      counts.at(static_cast<std::size_t>(stream)) = base + assigned * unit;
      enumerate(stream + 1, remaining_chunks - assigned);
    }
    counts.at(static_cast<std::size_t>(stream)) = base;
  };
  enumerate(0, chunks);
  return result;
}

struct Decision {
  std::vector<int> sm_counts;
  StreamScheduleResult schedule;
  double estimated_makespan = std::numeric_limits<double>::infinity();
  std::size_t evaluated_configurations = 0;
  bool uses_time_estimates = true;
};

struct GraphOnlyTask {
  int id = -1;
  std::vector<int> preds;
};

struct PlacementTrace {
  std::vector<int> order;
  std::unordered_map<int, int> rank;
};

inline std::vector<int> allocate_sm_by_dag_structure(
    const std::vector<long long>& stream_structural_load) {
  if (stream_structural_load.empty()) {
    throw std::invalid_argument("structural load must not be empty");
  }
  constexpr int sm_granularity = 8;
  constexpr int primary_context_remainder = 2;
  std::vector<int> sm_counts(stream_structural_load.size(), sm_granularity);
  sm_counts.front() += primary_context_remainder;
  int remaining_units =
      (kSchedulingReferenceSmCount - primary_context_remainder -
       sm_granularity * static_cast<int>(sm_counts.size())) /
      sm_granularity;

  while (remaining_units-- > 0) {
    std::size_t selected_stream = 0;
    for (std::size_t stream = 1; stream < sm_counts.size(); ++stream) {
      const long double candidate_load =
          static_cast<long double>(stream_structural_load[stream]) /
          sm_counts[stream];
      const long double selected_load =
          static_cast<long double>(stream_structural_load[selected_stream]) /
          sm_counts[selected_stream];
      if (candidate_load > selected_load) selected_stream = stream;
    }
    sm_counts[selected_stream] += sm_granularity;
  }
  return sm_counts;
}

inline Decision search_dag_structure(
    const std::vector<TaskSpec>& input_tasks,
    int maximum_stream_count = kMaximumConfiguredStreamCount,
    Algorithm algorithm = Algorithm::DagStructure,
    PlacementTrace* trace = nullptr, bool id_order_control = false) {
  if (input_tasks.empty()) {
    throw std::invalid_argument("tasks must not be empty");
  }
  if (maximum_stream_count <= 0 ||
      maximum_stream_count > kMaximumConfiguredStreamCount) {
    throw std::invalid_argument("invalid maximum stream count");
  }

  // Keep processing-time and kernel-work fields out of this algorithm.
  std::vector<GraphOnlyTask> tasks;
  tasks.reserve(input_tasks.size());
  for (const auto& task : input_tasks) {
    tasks.push_back(GraphOnlyTask{task.id, task.preds});
  }

  std::unordered_map<int, std::size_t> index_by_id;
  std::unordered_map<int, std::vector<int>> successors;
  std::unordered_map<int, int> remaining;
  for (std::size_t index = 0; index < tasks.size(); ++index) {
    if (!index_by_id.emplace(tasks[index].id, index).second) {
      throw std::invalid_argument("duplicate task id");
    }
    successors.emplace(tasks[index].id, std::vector<int>{});
    remaining.emplace(tasks[index].id,
                      static_cast<int>(tasks[index].preds.size()));
  }
  for (const auto& task : tasks) {
    for (const int predecessor : task.preds) {
      const auto found = successors.find(predecessor);
      if (found == successors.end()) {
        throw std::invalid_argument("unknown predecessor in DAG");
      }
      found->second.push_back(task.id);
    }
  }

  std::vector<int> ready;
  for (const auto& task : tasks) {
    if (remaining.at(task.id) == 0) ready.push_back(task.id);
  }
  std::vector<int> topological_order;
  std::vector<int> level(tasks.size(), 0);
  int maximum_width = 0;
  while (!ready.empty()) {
    maximum_width = std::max(maximum_width, static_cast<int>(ready.size()));
    std::vector<int> current = std::move(ready);
    ready.clear();
    for (const int task_id : current) {
      topological_order.push_back(task_id);
      for (const int successor : successors.at(task_id)) {
        level.at(index_by_id.at(successor)) =
            std::max(level.at(index_by_id.at(successor)),
                     level.at(index_by_id.at(task_id)) + 1);
        if (--remaining.at(successor) == 0) ready.push_back(successor);
      }
    }
  }
  if (topological_order.size() != tasks.size()) {
    throw std::invalid_argument("cycle in task graph");
  }

  std::unordered_map<int, int> remaining_path_nodes;
  for (auto task_it = topological_order.rbegin();
       task_it != topological_order.rend(); ++task_it) {
    int rank = 1;
    for (const int successor : successors.at(*task_it)) {
      rank = std::max(rank, remaining_path_nodes.at(successor) + 1);
    }
    remaining_path_nodes.emplace(*task_it, rank);
  }

  const int stream_count =
      std::min(maximum_width, maximum_stream_count);
  if (trace) *trace = PlacementTrace{{}, remaining_path_nodes};

  for (const auto& task : tasks) {
    remaining.at(task.id) = static_cast<int>(task.preds.size());
  }
  ready.clear();
  for (const auto& task : tasks) {
    if (remaining.at(task.id) == 0) ready.push_back(task.id);
  }

  StreamScheduleResult schedule_result;
  schedule_result.stream_count = stream_count;
  std::vector<int> assigned_count(static_cast<std::size_t>(stream_count), 0);
  std::vector<long long> stream_structural_load(
      static_cast<std::size_t>(stream_count), 0);
  // The CPU-derived policies assign each task one logical slot.
  const bool unit_slots = algorithm != Algorithm::DagStructure;
  std::vector<std::unordered_set<int>> occupied_slots(stream_count);
  std::vector<int> earliest_slot(tasks.size(), 0);
  std::size_t scheduled_count = 0;
  while (!ready.empty()) {
    const auto selected = std::max_element(
        ready.begin(), ready.end(), [&](int left, int right) {
          if (id_order_control) return left > right;
          if (algorithm == Algorithm::Scfnet) {
            const int left_level = level.at(index_by_id.at(left));
            const int right_level = level.at(index_by_id.at(right));
            return left_level != right_level ? left_level > right_level
                                            : left > right;
          }
          if (remaining_path_nodes.at(left) != remaining_path_nodes.at(right)) {
            return remaining_path_nodes.at(left) <
                   remaining_path_nodes.at(right);
          }
          if (algorithm == Algorithm::Hlfnet) return left > right;
          const auto left_fanout = successors.at(left).size();
          const auto right_fanout = successors.at(right).size();
          return left_fanout != right_fanout ? left_fanout < right_fanout
                                             : left > right;
        });
    const int task_id = *selected;
    ready.erase(selected);
    if (trace) trace->order.push_back(task_id);

    int stream = 0;
    int order_key = 0;
    if (unit_slots) {
      const int release = earliest_slot.at(index_by_id.at(task_id));
      order_key = std::numeric_limits<int>::max();
      for (int candidate = 0; candidate < stream_count; ++candidate) {
        int slot = release;
        while (occupied_slots.at(candidate).contains(slot)) ++slot;
        if (slot < order_key) {
          order_key = slot;
          stream = candidate;
        }
      }
      occupied_slots.at(stream).insert(order_key);
    } else {
      stream = static_cast<int>(std::distance(
          assigned_count.begin(),
          std::min_element(assigned_count.begin(), assigned_count.end())));
      order_key = assigned_count.at(stream);
    }
    ++assigned_count.at(static_cast<std::size_t>(stream));
    stream_structural_load.at(static_cast<std::size_t>(stream)) +=
        remaining_path_nodes.at(task_id);
    schedule_result.task_stream.emplace(task_id, stream);
    // These values encode only per-stream ordering; they are not time estimates.
    schedule_result.task_start_time.emplace(task_id, order_key);
    schedule_result.task_finish_time.emplace(task_id, order_key + 1.0);
    ++scheduled_count;

    for (const int successor : successors.at(task_id)) {
      if (unit_slots) {
        int& release = earliest_slot.at(index_by_id.at(successor));
        release = std::max(release, order_key + 1);
      }
      if (--remaining.at(successor) == 0) ready.push_back(successor);
    }
  }
  if (scheduled_count != tasks.size()) {
    throw std::invalid_argument("DAG scheduler did not place every task");
  }

  Decision decision;
  decision.sm_counts = allocate_sm_by_dag_structure(stream_structural_load);
  decision.schedule = std::move(schedule_result);
  decision.evaluated_configurations = 1;
  decision.uses_time_estimates = false;
  return decision;
}

inline Decision search_exhaustive_configurations(
    const std::vector<TaskSpec>& tasks, Algorithm algorithm,
    int maximum_stream_count = kMaximumConfiguredStreamCount) {
  Decision best;
  constexpr double epsilon = 1.0e-12;
  for (int stream_count = 1; stream_count <= maximum_stream_count;
       ++stream_count) {
    for (const auto& sm_counts : feasible_sm_allocations(stream_count)) {
      StreamScheduleResult candidate = schedule(tasks, sm_counts, algorithm);
      ++best.evaluated_configurations;
      if (candidate.makespan < best.estimated_makespan - epsilon ||
          (std::abs(candidate.makespan - best.estimated_makespan) <= epsilon &&
           (best.sm_counts.empty() ||
            sm_counts.size() < best.sm_counts.size() ||
            (sm_counts.size() == best.sm_counts.size() &&
             sm_counts < best.sm_counts)))) {
        best.sm_counts = sm_counts;
        best.schedule = std::move(candidate);
        best.estimated_makespan = best.schedule.makespan;
      }
    }
  }
  if (best.sm_counts.empty()) {
    throw std::runtime_error("no scheduler configuration selected");
  }
  return best;
}

}  // namespace scheduler_comparison
