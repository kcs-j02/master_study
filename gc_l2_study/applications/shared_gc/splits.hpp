#pragma once
// For evaluation only. Cycle the largest partition through all positions.
inline void add_pool_inputs(std::map<std::string,Rows>& splits){
    for(auto [name,rows]:std::map<std::string,Rows>{
        {"q",{144,112}},{"r",{104,96,56}},{"s",{88,48,80,40}},{"t",{80,24,40,64,48}},
        {"u",{208,48}},{"v",{160,56,40}},{"w",{136,56,32,32}},{"x",{128,40,32,24,32}}
    }){
        for(size_t i=0;i<rows.size();++i){
            splits.emplace(name+std::to_string(i),rows);
            std::rotate(rows.rbegin(),rows.rbegin()+1,rows.rend());
        }
    }
}
