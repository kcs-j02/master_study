"""Ranking fixed before screening. No shape-specific choice is allowed."""
def rank_key(summary):
    return (int(summary['margin']),int(summary['triple']),float(summary['gpu_saving']))
def eligible(by_model):
    return all(r[k]>0 for r in by_model for k in ['delta_pt','dram_saving','gpu_saving'])
