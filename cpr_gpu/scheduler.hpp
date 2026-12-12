#pragma once

#include "../experiments/scheduler_comparison/scheduler_algorithms.hpp"

namespace scheduler_comparison {

inline std::vector<bool> critical_streams(
    const std::vector<TaskSpec>& tasks, const GraphData& graph,
    const StreamScheduleResult& schedule) {
  // Trace tight DAG and stream-order edges back from the last completions.
  using Completion = std::pair<double, int>;
  std::vector<std::vector<Completion>> completions(schedule.stream_count);
  std::vector<int> pending;
  for (const auto& task : tasks) {
    const double finish = schedule.task_finish_time.at(task.id);
    if (std::abs(finish - schedule.makespan) <= makespan_epsilon) {
      pending.push_back(task.id);
    }
    if (finish > schedule.task_start_time.at(task.id)) {
      completions.at(schedule.task_stream.at(task.id)).emplace_back(finish, task.id);
    }
  }
  for (auto& stream : completions) std::sort(stream.begin(), stream.end());

  std::unordered_set<int> seen;
  std::vector<bool> critical(schedule.stream_count, false);
  while (!pending.empty()) {
    const int task_id = pending.back();
    pending.pop_back();
    if (!seen.insert(task_id).second) continue;
    const int stream = schedule.task_stream.at(task_id);
    const double start = schedule.task_start_time.at(task_id);
    if (schedule.task_finish_time.at(task_id) > start) critical.at(stream) = true;
    for (const int pred : graph.task.at(task_id)->preds) {
      if (std::abs(schedule.task_finish_time.at(pred) - start) <= makespan_epsilon) {
        pending.push_back(pred);
      }
    }
    const auto& stream_completions = completions.at(stream);
    const auto previous = std::lower_bound(
        stream_completions.begin(), stream_completions.end(), start - makespan_epsilon,
        [](const Completion& entry, double time) { return entry.first < time; });
    if (previous != stream_completions.end() && previous->second != task_id &&
        previous->first <= start + makespan_epsilon) {
      pending.push_back(previous->second);
    }
  }
  return critical;
}

inline Decision search_cpr(
    const std::vector<TaskSpec>& tasks, int maximum_stream_count) {
  const auto graph = make_graph(tasks);
  Decision best;
  const int chunks = (kSchedulingReferenceSmCount - primary_remainder) / sm_unit;
  for (int stream_count = 1; stream_count <= maximum_stream_count; ++stream_count) {
    std::vector<int> counts(stream_count, (chunks / stream_count) * sm_unit);
    for (int stream = 0; stream < chunks % stream_count; ++stream) {
      counts.at(stream) += sm_unit;
    }
    counts.front() += primary_remainder;
    auto current = schedule(tasks, counts, Algorithm::Heft);
    ++best.evaluated_configurations;

    while (true) {
      const auto critical = critical_streams(tasks, graph, current);
      auto next_counts = counts;
      StreamScheduleResult next;
      double next_makespan = current.makespan;
      for (int receiver = 0; receiver < stream_count; ++receiver) {
        if (!critical.at(receiver)) continue;
        for (int donor = 0; donor < stream_count; ++donor) {
          const int minimum = sm_unit + (donor == 0 ? primary_remainder : 0);
          if (donor == receiver || counts.at(donor) <= minimum) continue;
          auto candidate_counts = counts;
          candidate_counts.at(donor) -= sm_unit;
          candidate_counts.at(receiver) += sm_unit;
          auto candidate = schedule(tasks, candidate_counts, Algorithm::Heft);
          ++best.evaluated_configurations;
          if (candidate.makespan < next_makespan - makespan_epsilon) {
            next_makespan = candidate.makespan;
            next_counts = std::move(candidate_counts);
            next = std::move(candidate);
          }
        }
      }
      if (next_counts == counts) break;
      counts = std::move(next_counts);
      current = std::move(next);
    }

    if (current.makespan < best.estimated_makespan - makespan_epsilon) {
      best.sm_counts = std::move(counts);
      best.estimated_makespan = current.makespan;
      best.schedule = std::move(current);
    }
  }
  return best;
}

}  // namespace scheduler_comparison
