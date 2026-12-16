"""Rebuild the cross-study catalog using only recorded, matched GC contrasts."""
import csv
from pathlib import Path
from statistics import mean, median

here = Path(__file__).resolve().parent
root = here.parents[1]
gc = "gc_l2_study/"
app = gc + "applications/"
out = []
def read(file):
    with (root/file).open() as f:
        return list(csv.DictReader(f))

def one(file, **kw):
    rows = [r for r in read(file) if all(r[k]==v for k,v in kw.items())]
    assert len(rows)==1,(file, kw)
    return rows[0]

def add(group,name,setup,file,a,b,l=None,m=None,d=None,e=None,scale=1):
    a,b=float(a)*scale,float(b)*scale
    assert 0<b<a,(name,a,b)
    saved=100*(1-b/a)
    def fmt(x):
        return '' if x is None else f'{float(x):.2f}'
    out.append([group,name,setup,f'{a:.6f}',f'{b:.6f}',fmt(saved),fmt(l),fmt(m),
                fmt(None if d is None else 100*(1-float(e)/float(d))),file])

for folder,names in [
    ('web_priority',{'Google':'web-Google','BerkStan':'web-BerkStan'}),
    ('numeric_priority/general',{'atmosmodd':'atmosmodd（大気）'}),
    ('numeric_priority',{'thermal2':'thermal2（熱伝導）','tmt_sym':'tmt_sym（電磁場）',
                         'G3_circuit':'G3_circuit（回路）','parabolic_fem':'parabolic_fem（移流拡散反応）'})]:
    f='results/'+folder+'/summary.csv'
    for job,name in names.items():
        def numbers(metric):
            x=one(f,app=job,baseline='nogc',metric=metric)
            return x['baseline_mean'],x['rank_mean']
        add('公開グラフ・疎行列',name,'重要度順・補助48 SM',f,*numbers('ms'),*numbers('l2_pct'),*numbers('dram_bytes'))

f=app+'static_pair/aggregate.csv'
for tag,name in [('wh','Whisper tiny.en / CT2'),('tm','OPUS-MT / CT2'),('tl','SmolLM2 / CT2'),('mx','OPUS-MT / Marian 1024')]:
    r=one(f,subset=tag,baseline='base',test='gc')
    add('公開モデルの出力処理',name,'56 SM共有・'+r['faster']+'/16短縮',f,r['base_ms'],r['test_ms'],r['base_l2'],r['test_l2'],r['base_MB'],r['test_MB'])

f=gc+'additional_apps/comparison.csv'
for job,name,setup in [('llm192_1024','GPT-2 / llm.c 版4','192＋64行・58/56 SM'),
                       ('opt255_512','GPT-2 / llm.c 版7','255＋1行・58/56 SM'),
                       ('box','boxFilter / Kodak','24枚・5列'),('teapot','boxFilter / teapot1024','付属画像・5列')]:
    r=one(f,job=job)
    if job=="opt255_512":
        r["l2_on"]=median(float(x["pct"]) for x in read(gc+"additional_apps/profile.csv") if x["job"]==job and x["policy"]=="joint2")
    add('公開モデルの出力処理' if 'GPT' in name else '公開画像処理',name,setup,f,r['off_ms'],r['on_ms'],r['l2_off'],r['l2_on'],r['read_off_MB'],r['read_on_MB'])
f=gc+'methods/gc_effect.csv'
for job in ['llm3_1024','llm255_1024']:
    r=one(f,job=job)
    add('公開モデルの出力処理','GPT-2 / llm.c 版4',r['rows']+'行・'+r['sm']+' SM',f,r['off_ms'],r['gc_ms'],r['off_l2'],r['gc_l2'],r['off_read_MB'],r['gc_read_MB'])

def pair(group,name,setup,f,keys,time,l2,dram):
    a,b=[one(f,**q) for q in keys]
    add(group,name,setup,f,a[time],b[time],a[l2],b[l2],a[dram],b[dram])
pair('公開画像処理','recursiveGaussian / Kodak','24枚・5列',gc+'joint/summary.csv',
     [dict(job='gaussian',policy=p) for p in ['shared5','joint5']],'median_ms','l2_pct','dram_read_MB')
pair('合成入力','正規化相互相関（NCC）','16,384画素・56/58 SM',gc+'summary.csv',
     [dict(pixels='16384',plan=p) for p in ['shared','equal']],'median_ms','l2_pct','dram_read_MB')
pair('合成入力','前処理＋NCC','1,024枚・58/56 SM',gc+'edge/summary.csv',
     [dict(images='1024',job='pipeline',policy=p) for p in ['edge_shared','edge_gc']],'median_ms','l2_pct','dram_read_MB')

f='results/gc_l2/confirm/summary.csv'
for case,config,prof in [('main','512ブロック・32 SM','profile'),('long','長い履歴・32 SM',None),('tuned','8,192ブロック・64 SM','tuned_profile')]:
    def vals(c,metric):
        x=one(f,case=c,metric=metric)
        return x['shared'],x['gc']
    extras=(*vals(prof,'l2_pct'),*vals(prof,'dram_read_gb')) if prof else ()
    add('合成入力','EmbeddingBag 2表',config,f,*vals(case,'elapsed_ms'),*extras)
f='results/scheduler_comparison_blur_profiler/independence/paired.csv'
for mode,label in [('common_parallel','同じ入力'),('separate_parallel','独立入力')]:
    def metric(k):
        r=one(f,condition=mode,metric=k)
        return r['shared'],r['partitioned']
    add('合成入力','並列ぼかし2本',label+'・NCU区間',f,*metric('range_ns'),*metric('l2_hit_pct'),*metric('dram_read_bytes'),scale=1e-6)

f='results/scheduler_comparison_image_gc/paired_summary.csv'
r=read(f)[0]
add('条件依存','Image Processing','旧配置・通常＋40/32 SM',f,r['shared_mean_ms'],r['partitioned_mean_ms'])
f='results/benchmark_evaluation/latest-all/all_results.csv'
add('条件依存','HITS','標準規模・既存配置＋均等',f,*[one(f,benchmark='hits',method=k)['mean_gpu_kernel_ms'] for k in ['existing_method','existing_method_green_context']])
f=gc+'joint/effects.csv'
r=one(f,job='flow',width='4')
add('条件依存','HSOpticalFlow','探索時・90/8/8/8 SM',f,r['shared_ms'],r['gc_ms'])
f=app+'effects.csv'
for job in ['lm_e','lm_f']:
    r=one(f,job=job)
    add('条件依存','SmolLM2 / GGML',r['rows']+'行・'+r['sm']+' SM',f,r['off_ms'],r['gc_ms'],r['off_l2'],r['gc_l2'],r['off_MB'],r['gc_MB'])
f=app+'paired/pairs.csv'
r=one(f,job='mt_e',scheduler='cap2')
add('条件依存','OPUS-MT / Marian 512','2列上限・分割E・16 SM',f,r['off_ms'],r['gc_ms'],r['off_l2'],r['gc_l2'],r['off_MB'],r['gc_MB'])
f='results/sharing_priority/summary.csv'
for job,method,name,setup in [('Stanford','bfirst','web-Stanford','B先'),('ASIC_680k','hlf','ASIC_680k（回路）','HLFNET'),('DIV2K','id','DIV2K 局所分散','ID順')]:
    r=one(f,app=job)
    add('条件依存',name,setup+'・補助48 SM',f,r[method+'_0_ms'],r[method+'_48_ms'])
f='results/importance_static/h100/summary.csv'
for n,sm in [('512','48'),('8192','64')]:
    r=one(f,graph='dag',blocks=n,baseline='shared')
    add('旧実験・探索','推薦の4タスク',n+'ブロック・事前選択'+sm+' SM',f,r['baseline_ms'],r['auto_ms'])
def sgemm(sm):
    path='results/gc_l2/sweep-'+sm+'.csv'
    with (root/path).open() as h:
        x=[float(r[-1]) for r in csv.reader(h) if r[:5]==[sm,'24','1','1024','24']]
    assert len(x)==4
    return mean(x)
add('旧実験・探索','cuBLAS 内積検索','24 MiB・1件・1,024次元', 'results/gc_l2/sweep-48.csv',sgemm('0'),sgemm('48'))
groups=list(dict.fromkeys(x[0] for x in out))
out.sort(key=lambda x:groups.index(x[0]))
with (here/'gc_cases.csv').open('w',encoding='utf-8-sig') as h:
    w=csv.writer(h)
    w.writerow(['分類','処理・入力','設定','GCなし_ms','GCあり_ms','短縮率_pct','L2なし_pct','L2あり_pct','DRAM読出削減率_pct','比較元ファイル'])
    w.writerows(out)

notes = {
groups[0]: """以前の「GCが効いた7件」に該当する。同じ4タスクの投入順・配置を固定した比較。Webはリンクの集計、疎行列は最小二乗勾配の計算で、公開入力にCUBとThrustを適用した。全7件でL2上昇・DRAM読出減・時間短縮がそろった。疎行列では残差を先に作り行列積を2回に減らす別実装がさらに速い。""",
groups[1]: """CT2はCTranslate2。入力はWhisperがLibriSpeech小規模版、OPUS-MTがMulti30K、SmolLM2がWikiText-2。各入力256行の16分割の集計で、時間・読出量は幾何平均、L2は算術平均。CT2は48条件中46件で時間短縮、32件で3指標が同時に改善。全列が2段なので、重要度で担当を変える効果は判別できない。GPT-2はllm.cの公開検証データを分割した個別例。いずれも測定範囲は確率変換と採点で、モデル全体は未測定。""",
groups[2]: """NVIDIA CUDA Samplesのカーネルを使用。5列の配分は24/24/24/24/18 SM。recursiveGaussianは101組中100組で短縮。boxFilterは小差で、Kodakでは101組中61組。""",
groups[3]: """NCCは正規化相互相関によるテンプレート照合。単体は2,048枚、前処理付きは1,024枚で、いずれも128×128画素。EmbeddingBagは推薦用埋め込みの集約で、512ブロックから8,192ブロックに増やし32 SMのままにすると11.67%延長した。ぼかしはNsight Computeの計測区間で、画像処理全体とは別集計。""",
groups[4]: """個別の配置・入力で短縮した例。最新の56 SM共有では画像処理が3.15%、HSOpticalFlowが9.41%、SmolLM2のGGML版が23.56%、Marian 512が3.71%延びた。HSOpticalFlowの4列は探索した候補で、1列がより速かった。HITSの大規模版では改善しなかった。末尾のWeb・回路・画像3件は別の投入順での微差で、重要度順の主比較では遅くなった。""",
groups[5]: """推薦の4タスクは事前計測でSM数を決めた過去の実験。512ブロックでは逐次実行がさらに速い。cuBLASは4反復ずつの予備探索から取り出した例で、確証的な結果に含めない。GCなしの値は results/gc_l2/sweep-0.csv に収録。"""
}
md=['# GCで実行時間が短くなった処理と入力の一覧',
    '[PDF](../../paper/gc_cases.pdf) ／ [出典付きCSV](gc_cases.csv) ／ [再集計スクリプト](build.py)',
    '保存済みのH100実験から、同じタスク配置・投入順でGCなしよりGPU時間が短くなった処理を入力別に整理した。代表条件と小差の例を含む。各行は実験条件で、アプリケーションの数を表さない。繰り返し測定や全配分の列挙は各出典を参照。新しい実機測定は行っていない。',
    '時間短縮率は 100 ×（1 − GCあり時間 ÷ GCなし時間）。L2はヒット率、DRAMは読み出し削減率。空欄はこの比較での値がないもの。GCの作成・破棄を含む高速化や統計的有意性、L2単独の因果を意味しない。']
for g in groups:
    table=['|対象|条件|GCなし ms|GCあり ms|短縮|L2率の変化（%）|DRAM減|出典|','|---|---|---:|---:|---:|---:|---:|---|']
    for kind,name,setup,a,b,s,l,m,d,source in out:
        if kind!=g:continue
        ls=l+' → '+m if l else '—'
        ds=d+'%' if d else '—'
        table.append(f'|{name}|{setup}|{float(a):.4f}|{float(b):.4f}|{s}%|{ls}|{ds}|[CSV](../../{source})|')
    md.extend(['## '+g,'\n'.join(table),notes[g]])
md.extend(['## 区別した実験',
    '- [以前の7件の定義](../../experiments/sharing_priority/README.md)と[疎行列の別実装](../../experiments/public_priority/NUMERIC.md)。入力が異なる例を、独立したアプリケーションの件数として合算しない。\n'
    '- [同じ56 SMの比較](../applications/static_pair/README.md)では全7設定112条件を合わせると0.60%延長。Qwen2.5 / GGMLも16件全てで延長。[前の別実験](../applications/wave_validation/aggregate.csv)で作成・破棄を含めたCT2は単発で2.24%延長、100回再利用で7.45%短縮した。\n'
    '- [MovieLensとDIV2Kの画像処理](../../experiments/public_priority/README.md)、[web-NotreDame](../../results/web_priority/summary.csv)、[分離畳み込み・DCT](../joint/effects.csv)、[convolutionTexture](../additional_apps/effects.csv)、[Vector Square・Black-Scholes・Machine Learning・Deep Learning](../../results/benchmark_evaluation/latest-all/all_results.csv)は主比較でGCによる時間短縮を確認できなかった。\n'
    '- [異種グラフ集約・3D LUT色補正・候補再評価など](../../experiments/priority_l2/README.md)はGC固定の配置・投入順の比較。[no_sm_allocation](../../experiments/ablation/strict_ablation.cu)も均等配分のGCを使用しており、GCなしとの比較から除外した。\n'
    '- [単純な競合負荷](../../results/simple_gc_latency/trials.csv)は短い処理の応答遅延を抑えたが、全処理が終わるまでの時間は延びた。'])
(here/'README.md').write_text('\n\n'.join(md)+'\n')

if __name__=='__main__':
    import json, sys
    if '--pdf' in sys.argv:
        import typst
        items=[]
        for g in groups:
            table=[]
            for kind,name,setup,a,b,s,l,m,d,source in out:
                if kind==g:
                    table.append([name,setup,f'{float(a):.4f}',f'{float(b):.4f}',s+'%',l+' → '+m if l else '—',d+'%' if d else '—'])
            items.append(dict(title=g,rows=table,note=notes[g]))
        pdf,w=typst.compile_with_warnings(str(here/'cases.typ'),sys_inputs={'data':json.dumps(items,ensure_ascii=False)})
        assert not w,w
        (root/'paper/gc_cases.pdf').write_bytes(pdf)
