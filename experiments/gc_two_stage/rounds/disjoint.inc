// Extra mode for the validation harness only. Split once and retain both
// contexts until the final run. The primary stream is unused in this mode.
CUgreenCtx main_gc = nullptr;
void split_static(unsigned aux) {
    CUdevResource part{}, rest{};
    CU_DEV_SM_RESOURCE_GROUP_PARAMS p{};
    p.smCount = aux;
    OK(cuDevSmResourceSplit(&part,1,&full,&rest,0,&p));
    if (part.sm.smCount != aux || rest.sm.smCount != full.sm.smCount-aux)
        throw std::logic_error("unexpected partition");
    auto make_context = [&](CUdevResource& group, CUgreenCtx& gc) {
        CUdevResourceDesc desc{};
        OK(cuDevResourceGenerateDesc(&desc,&group,1));
        OK(cuGreenCtxCreate(&gc,desc,dev,CU_GREEN_CTX_DEFAULT_STREAM));
    };
    auto attach = [&](CUgreenCtx gc, cudaStream_t& s, unsigned expected) {
        OK(cuGreenCtxStreamCreate(&s,gc,CU_STREAM_NON_BLOCKING,0));
        CUdevResource r{};
        OK(cuStreamGetDevResource(s,&r,CU_DEV_RESOURCE_TYPE_SM));
        if (r.sm.smCount!=expected) throw std::logic_error("wrong stream width");
    };
    OK(cudaStreamDestroy(main));
    make_context(rest,main_gc);
    attach(main_gc,main,114-aux);
    pooled=true;
    make_context(part,workers.back().gc);
    for (auto& w:workers) attach(workers.back().gc,w.s,aux);
}
