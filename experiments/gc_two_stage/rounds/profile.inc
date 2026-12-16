// Profile a subset after timing. SM allocation decisions are already frozen.
if(mode=="profile"){
    const char* path=std::getenv("GC_PROFILE_SET");
    if(!path)throw std::logic_error("profile set missing");
    std::ifstream f(path);
    if(!f)throw std::logic_error("profile set unreadable");
    std::string input,arm;
    std::set<std::string> allowed;
    while(f>>input>>arm)if(input==job)allowed.insert(arm);
    runs.erase(std::remove_if(runs.begin(),runs.end(),[&](const auto& r){
        return !allowed.count(r->name);
    }),runs.end());
    if(runs.size()!=allowed.size())throw std::logic_error("profile set mismatch");
}
