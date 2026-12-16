#pragma once
#include "blocks.cuh"
namespace block_width {
// Keep the half-device width on a tie. Only a strict reduction of
// the combined estimate justifies changing the SM budget.
inline int revised(const Layers& layers,int half,int unit,int device){
    int best=half;
    for(int width:{half-unit,half+unit}){
        if(width<unit||width>device)continue;
        if(estimate(layers,width,device).combined < estimate(layers,best,device).combined)
            best=width;
    }
    return best;
}
}
