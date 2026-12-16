"""Teacher-forced reference scoring. Generate logits once, on the CPU."""
import os
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
from pathlib import Path
import sys, gzip, io, hashlib, struct
import numpy as np, torch, soundfile, pyarrow.parquet as pq
from transformers import AutoTokenizer,AutoModelForCausalLM,MarianMTModel,WhisperForConditionalGeneration,WhisperProcessor
torch.set_num_threads(6)
torch.manual_seed(0)
root=Path(sys.argv[1])
N=256

def save(tag,pairs):
    a=[];b=[]
    for idx,(x,y) in enumerate(pairs,1):
        assert x.ndim==2 and y.ndim==1 and len(x)==len(y)
        a.append(x);b.append(y)
        if sum(map(len,b))>=N:break
    logits=torch.cat(a)[:N].float().contiguous()
    targets=torch.cat(b)[:N].long().contiguous()
    assert len(logits)==N and logits.isfinite().all()
    ll=torch.nn.functional.cross_entropy(logits.double(),targets)
    path=root/(tag+'.bin')
    with path.open('wb') as f:
        f.write(struct.pack('<iid',*logits.shape,ll.item()))
        f.write(targets.numpy().astype('<i4').tobytes())
        f.write(logits.numpy().astype('<f4').tobytes())
    print(tag,'examples',idx,'shape',list(logits.shape),'mean_nll',ll.item(),'sha256',hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)

def translation():
    tok=AutoTokenizer.from_pretrained(root/'mt')
    model=MarianMTModel.from_pretrained(root/'mt',use_safetensors=False,weights_only=True).eval()
    with gzip.open(root/'test.en','rt') as a,gzip.open(root/'test.de','rt') as b:
        for src,tgt in zip(a,b):
            enc=tok(src.strip(),text_target=tgt.strip(),return_tensors='pt')
            yield model(**enc).logits[0],enc.labels[0]

def speech():
    proc=WhisperProcessor.from_pretrained(root/'wh',use_fast=True)
    model=WhisperForConditionalGeneration.from_pretrained(root/'wh',use_safetensors=True).eval()
    ds=pq.read_table(root/'librispeech.parquet').to_pylist()
    for row in ds:
        x,sr=soundfile.read(io.BytesIO(row['audio']['bytes']),dtype='float32')
        f=proc.feature_extractor(x,sampling_rate=sr,return_tensors='pt').input_features
        tokens=proc.tokenizer(' '+row['text'].lower(),return_tensors='pt').input_ids
        assert tokens[0,0].item()==model.config.decoder_start_token_id
        # Score text + EOS conditional on all prefix symbols.
        start=len(proc.tokenizer.prefix_tokens)
        output=model(input_features=f,decoder_input_ids=tokens[:,:-1]).logits
        yield output[0,start-1:],tokens[0,start:]

def language(tag):
    tok=AutoTokenizer.from_pretrained(root/tag)
    model=AutoModelForCausalLM.from_pretrained(root/tag,use_safetensors=True,torch_dtype=torch.float32).eval()
    corpus='\n\n'.join(pq.read_table(root/'wikitext.parquet').column('text').to_pylist()[:100])
    ids=tok(corpus,return_tensors='pt',add_special_tokens=False).input_ids[:,:N+1]
    yield model(input_ids=ids[:,:-1]).logits[0],ids[0,1:]
with torch.inference_mode():
    for tag in sys.argv[2:]:
        save(tag,translation() if tag=='mt' else speech() if tag=='wh' else language(tag))
