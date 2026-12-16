"""Download actual checkpoints, corpora and upstream kernels, all outside this repository."""
from pathlib import Path
import concurrent.futures, hashlib, subprocess, sys
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
items={}
def add(prefix,base,files):
    for name in files.split():items[prefix+'/'+name]=base+name
add('mt','https://huggingface.co/Helsinki-NLP/opus-mt-en-de/resolve/6183067f769a302e3861815543b9f312c71b0ca4/','config.json pytorch_model.bin source.spm target.spm tokenizer_config.json vocab.json')
add('lm','https://huggingface.co/HuggingFaceTB/SmolLM2-135M/resolve/93efa2f097d58c2a74874c7e644dbc9b0cee75a2/','config.json model.safetensors tokenizer.json tokenizer_config.json special_tokens_map.json')
add('wh','https://huggingface.co/openai/whisper-tiny.en/resolve/87c7102498dcde7456f24cfd30239ca606ed9063/','config.json model.safetensors tokenizer.json tokenizer_config.json special_tokens_map.json preprocessor_config.json vocab.json merges.txt normalizer.json added_tokens.json')
add("qw","https://huggingface.co/Qwen/Qwen2.5-0.5B/resolve/060db6499f32faf8b98477b0a26969ef7d8b9987/","config.json model.safetensors tokenizer.json tokenizer_config.json")
add('ct','https://raw.githubusercontent.com/OpenNMT/CTranslate2/b3c82e9855f491bbe26ed04cbca8facf4609dfc3/','src/ops/softmax_gpu.cu src/cuda/helpers.h')
add('marian','https://raw.githubusercontent.com/marian-nmt/marian-dev/c9f287db75b4ed27979717ff0cf543000e2e5b2e/','src/tensors/gpu/tensor_operators.cu src/tensors/gpu/cuda_helpers.h')
add('llama','https://raw.githubusercontent.com/ggml-org/llama.cpp/8ea3a8cca4b68d767486c86d16d291d6884ffcd3/','ggml/src/ggml-cuda/softmax.cu ggml/src/ggml-cuda/common.cuh')
items['librispeech.parquet']='https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy/resolve/main/clean/validation-00000-of-00001.parquet'
items['wikitext.parquet']='https://huggingface.co/datasets/Salesforce/wikitext/resolve/main/wikitext-2-raw-v1/test-00000-of-00001.parquet'
for lang in ['en','de']:
 items['test.'+lang]='https://raw.githubusercontent.com/multi30k/dataset/master/data/task1/raw/test_2016_flickr.'+lang+'.gz'
manifest=Path(__file__).with_name('sources.sha256')
expected={s.split()[1]:s.split()[0] for s in manifest.read_text().splitlines()} if manifest.exists() else {}
def download(name):
    path=root/name
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        tmp=path.with_suffix(path.suffix+'.part')
        subprocess.run(['curl','--retry','2','--max-time','200','-fsSL',items[name],'-o',str(tmp)],check=True)
        tmp.replace(path)
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    if expected and h.hexdigest()!=expected[name]:raise ValueError(name)
    print(name,path.stat().st_size,flush=True)
    return h.hexdigest()+'  '+name
with concurrent.futures.ThreadPoolExecutor(6) as ex:
    hashes=list(ex.map(download,sorted(items)))
(root/'sources.sha256').write_text('\n'.join(hashes)+'\n')
