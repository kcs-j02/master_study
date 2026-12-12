#!/usr/bin/env python3

from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "transformer_decode.stg"
LAYERS = 40
TASKS_PER_LAYER = 14

OPERATION_TIMES = (
    ("query_projection", 100),
    ("key_projection", 100),
    ("value_projection", 100),
    ("rope", 5),
    ("attention_scores", 40),
    ("softmax", 5),
    ("attention_context", 40),
    ("attention_output_projection", 100),
    ("attention_residual_rmsnorm", 5),
    ("mlp_gate_projection", 270),
    ("mlp_up_projection", 270),
    ("swiglu", 10),
    ("mlp_down_projection", 270),
    ("mlp_residual_rmsnorm", 5),
)


def main() -> None:
    tasks: list[tuple[int, int, list[int], str]] = []

    for layer in range(LAYERS):
        base = layer * TASKS_PER_LAYER
        previous_output = base - 1
        previous = [previous_output] if layer else []
        layer_tasks = [
            (base + 0, 0, previous),
            (base + 1, 1, previous),
            (base + 2, 2, previous),
            (base + 3, 3, [base + 0, base + 1]),
            (base + 4, 4, [base + 3]),
            (base + 5, 5, [base + 4, base + 2]),
            (base + 6, 6, [base + 5]),
            (base + 7, 7, [base + 6]),
            (base + 8, 8, [base + 7]),
            (base + 9, 9, [base + 8]),
            (base + 10, 10, [base + 8]),
            (base + 11, 11, [base + 9, base + 10]),
            (base + 12, 12, [base + 11]),
            (base + 13, 13, [base + 12] + previous),
        ]
        for task_id, operation, predecessors in layer_tasks:
            name, proc_time = OPERATION_TIMES[operation]
            tasks.append((task_id, proc_time, predecessors, f"layer_{layer}_{name}"))

    vocabulary_task = LAYERS * TASKS_PER_LAYER
    final_hidden_task = vocabulary_task - 1
    tasks.append((vocabulary_task, 650, [final_hidden_task], "vocabulary_projection"))
    tasks.append((vocabulary_task + 1, 5, [vocabulary_task], "argmax_next_token"))

    lines = [
        f"{len(tasks)}  # synthetic-weight 13B-class Transformer decode DAG",
        "# 40 decoder layers; one-token decode attends to the cached context.",
    ]
    for task_id, proc_time, predecessors, name in tasks:
        pred_list = " ".join(str(predecessor) for predecessor in predecessors)
        lines.append(
            f"{task_id} {proc_time} {len(predecessors)}"
            f"{' ' + pred_list if pred_list else ''}  # {name}"
        )
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(tasks)} tasks to {OUTPUT}")


if __name__ == "__main__":
    main()
