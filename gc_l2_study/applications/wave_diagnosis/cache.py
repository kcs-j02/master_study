"""Additional global-load path counters for all CT2 four/five stream cases and controls."""
import measure as m
names='''l1tex__t_sectors_pipe_lsu_mem_global_op_ld_lookup_hit.sum
l1tex__t_sectors_pipe_lsu_mem_global_op_ld_lookup_miss.sum
lts__t_sectors_srcunit_tex_op_read_lookup_hit.sum
lts__t_sectors_srcunit_tex_op_read_lookup_miss.sum
lts__t_sectors_lookup_hit.sum
lts__t_sectors_lookup_miss.sum
dram__bytes_read.sum
sm__ctas_launched.sum'''.split()
m.metrics=names
for k,jobs in enumerate([['wh_e','wh_f','wh_g','mt_o','mx_f','qw_k','lm_b'],
                         ['wh_d','wh_n','wh_o','wh_p'],
                         ['tm_'+s for s in 'defnop'],['tl_'+s for s in 'defnop']]):
    f=m.raw/f'{k:02d}_cache.csv'
    if not f.exists():
        print(f,jobs,flush=True)
        m.save(f,m.profile(jobs))
