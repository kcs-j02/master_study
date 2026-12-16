#!/bin/bash
set -eu
flags=(--replay-mode app-range --clock-control none --cache-control none --csv --page raw --print-units base)
exe=(/tmp/ga_transpose gaussian profile "${SAMPLES:-/tmp/edge_public}/kodak.bin")
ncu "${flags[@]}" --print-metric-instances values --metrics sm__ctas_launched.sum,sm__cycles_active.sum "${exe[@]}" >/tmp/ga_dist.log
metrics=sm__ctas_launched.sum,sm__ctas_active.sum,sm__cycles_active.sum,sm__warps_active.sum,smsp__inst_executed.sum,smsp__warps_issue_stalled_long_scoreboard.sum,smsp__warps_issue_stalled_barrier.sum,lts__t_sectors_op_read_lookup_hit.sum,lts__t_sectors_op_read_lookup_miss.sum,dram__bytes_read.sum,dram__bytes_write.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_ld.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_st.sum
ncu "${flags[@]}" --metrics "$metrics" "${exe[@]}" >/tmp/ga_tcounter.log
