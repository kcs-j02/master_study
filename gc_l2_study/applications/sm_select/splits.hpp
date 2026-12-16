#pragma once
inline void add_selection_holdout(std::map<std::string,Rows>& splits){
    for(auto [name,rows]:std::map<std::string,Rows>{
        {"z2",{184,72}}, {"z3",{136,80,40}},
        {"z4",{104,72,56,24}}, {"z5",{96,56,48,32,24}}
    }){
        for(size_t i=0;i<rows.size();++i){
            splits.emplace(name+std::to_string(i),rows);
            std::rotate(rows.rbegin(),rows.rbegin()+1,rows.rend());
        }
    }
}
