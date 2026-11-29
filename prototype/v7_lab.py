"""Local V7 qualification and controlled learning experiments; no automatic promotion."""
import argparse
import importlib.metadata as metadata
import json
import os
import platform
import sys
import time
import uuid
from pathlib import Path
import fast_research as lab
from fast_data import score,normalize
from v7_data import generate,training_messages,public_inputs,grade,FAMILIES

MODELS={k:f"mlx-community/Qwen2.5-{k}-Instruct-4bit" for k in ("0.5B","1.5B","3B")}
MODELS["smol3B"]="mlx-community/SmolLM3-3B-4bit"
DEFAULT_MODELS=["0.5B","1.5B","smol3B"]
MODEL_REVISIONS = {
    "0.5B": "a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3",
    "1.5B": "8b403126fc14f14cfc99bb4cfa72ecbc129ea677",
    "smol3B": "d3a7e0594d6642dbcfb7d149bed8b0bdf49f95ce",
}
LICENSE_NOTES={"3B":"Qwen research license; local research only, not the open release candidate",
               "smol3B":"Upstream Apache-2.0; verify conversion and derivative release obligations"}

def system_message(key):return "/no_think" if key=="smol3B" else None

def chat_messages(prompt,system=None):
    return ([{"role":"system","content":system}] if system else [])+[{"role":"user","content":prompt}]

def with_system(rows,system):
    return [{"messages":([{"role":"system","content":system}] if system else [])+r["messages"]} for r in rows]
HERE=Path(__file__).resolve()
PROTOCOL="v7-foundation-v1"

def write_jsonl(path,rows):
    path.write_text("".join(json.dumps(r)+"\n" for r in rows))

def prepare_model(key,deadline):
    root=lab.ROOT/"models"/key;root.mkdir(parents=True,exist_ok=True)
    model=root/"weights";receipt=root/"receipt.json"
    if receipt.exists():
        try:
            info = lab.read(receipt)
            if info["repo"] == MODELS[key] and lab.manifest(model) == info["files"]:
                return model, info
        except (ValueError, KeyError, TypeError, OSError):
            pass
        raise RuntimeError(
            f"Cached model verification failed for {key}. Close EvoCiv, move {root} "
            "to a backup location, reopen the app and retry to download a verified copy."
        )

    script = """import os,sys,json
os.environ["HF_HUB_DISABLE_XET"]="1"
from huggingface_hub import HfApi,snapshot_download
repo,folder,out,rev=sys.argv[1:]
try:
    rev=rev or HfApi().model_info(repo,token=False).sha
    snapshot_download(repo,revision=rev,local_dir=folder,token=False,allow_patterns=['*.json','*.safetensors','*.txt','*.jinja','*.model','*.tiktoken'])
except Exception as error:
    status=getattr(getattr(error,"response",None),"status_code",None)
    detail=f"HTTP {status}" if status else type(error).__name__
    raise SystemExit(f"Model download failed ({detail}).") from None
open(out,'w').write(json.dumps({'repo':repo,'revision':rev}))
"""
    try:
        lab.child([sys.executable, "-c", script, MODELS[key], str(model), str(root/"download.json"),
                   MODEL_REVISIONS.get(key, "")], root/"download.log", deadline, offline=False)
    except lab.WorkerError as error:
        raise RuntimeError(
            f"Could not download {key}. Check your internet connection and disk space, "
            f"then start the experiment again to retry. Details: {root/'download.log'}"
        ) from error
    if not (model/"config.json").is_file() or not list(model.glob("*.safetensors")):
        raise RuntimeError(f"Model download incomplete for {key}. Check available disk space and retry.")
    info = {**lab.read(root/"download.json"), "files": lab.manifest(model)}
    lab.atomic(receipt, info)
    return model, info

def worker(args):
    from mlx_lm import load,generate as infer
    from mlx_lm.sample_utils import make_sampler
    import mlx.core as mx
    model,tok=load(args.model_path,**({"adapter_path":args.adapter} if args.adapter else {}))
    rows=lab.read(Path(args.input));out=[]
    if any(set(r)!={"id","family","prompt"} for r in rows):raise ValueError("Inference inputs must not include labels")
    for i,r in enumerate(rows):
        mx.random.seed((args.seed+i)%2147483647)
        prompt=tok.apply_chat_template(chat_messages(r["prompt"],args.system_message),tokenize=False,add_generation_prompt=True)
        start=time.monotonic()
        raw=infer(model,tok,prompt=prompt,max_tokens=args.max_tokens,sampler=make_sampler(temp=0))
        count=len(tok.encode(raw,add_special_tokens=False))
        out.append({"id":r["id"],"output":raw.strip(),"output_tokens_estimate":count,
                    "possibly_truncated":count>=args.max_tokens-2,"prompt_tokens":len(tok.encode(prompt,add_special_tokens=False)),"seconds":time.monotonic()-start})
        print(f"{i+1}/{len(rows)}",flush=True)
    lab.atomic(Path(args.output),out)

def evaluate(model,adapter,rows,folder,label,args,deadline):
    inp=folder/(label+".input.json");out=folder/(label+".raw.json")
    lab.atomic(inp,public_inputs(rows))
    cmd=[sys.executable,str(HERE),"_worker","--model-path",str(model),"--input",str(inp),"--output",str(out),"--seed",str(args.seed),"--max-tokens",str(args.max_tokens)]
    system=system_message(model.parent.name)
    if system:cmd+=["--system-message",system]
    if adapter:cmd+=["--adapter",str(adapter)]
    print("Evaluating",label,flush=True)
    lab.child(cmd,folder/(label+".log"),deadline)
    graded=grade(rows,lab.read(out))
    summary={"scores":score(graded),"strict":sum(normalize(r["output"])==normalize(r["answer"]) for r in graded)/len(graded),
        "n":len(graded),"possibly_truncated":sum(r["possibly_truncated"] for r in graded),
        "output_tokens_estimate":sum(r["output_tokens_estimate"] for r in graded),
        "inference_seconds":sum(r["seconds"] for r in graded),
        "prompt_tokens":sum(r["prompt_tokens"] for r in graded)}
    result={**summary,"rows":graded}
    lab.atomic(folder/(label+".graded.json"),result)
    return result

def train(model,folder,rows,valid,reasoning,rate,args,deadline,parent=None):
    folder.mkdir();data=folder/"data";data.mkdir();adapter=folder/"adapter";adapter.mkdir()
    system=system_message(model.parent.name)
    write_jsonl(data/"train.jsonl",with_system(training_messages(rows,reasoning),system))
    write_jsonl(data/"valid.jsonl",with_system(training_messages(valid,reasoning),system))
    cmd=[sys.executable,"-m","mlx_lm","lora","--model",str(model),"--train","--data",str(data),
         "--adapter-path",str(adapter),"--iters",str(args.steps),"--batch-size","1","--max-seq-length","384",
         "--learning-rate",str(rate),"--num-layers","8","--seed",str(args.seed),
         "--mask-prompt","--steps-per-eval",str(args.steps),"--val-batches","4","--steps-per-report","10","--save-every",str(args.steps)]
    if parent is not None:
        parent_path=lab.verify_version(parent)
        cmd+=["--resume-adapter-file",str(parent_path/"adapters.safetensors")]
    lab.atomic(folder/"recipe.json",{"command":cmd,"data":lab.manifest(data),"reasoning":reasoning,"parent":parent})
    print("Training",folder.name,flush=True);start=time.monotonic()
    lab.child(cmd,folder/"train.log",deadline)
    rec={"id":folder.name,"adapter":str(adapter),"files":lab.manifest(adapter)}
    lab.verify_version(rec)
    if parent is not None:lab.verify_version(parent)
    return rec,time.monotonic()-start

def compact(r):return {k:v for k,v in r.items() if k!="rows"}
def prompts(rows):return {r["prompt"] for r in rows}
def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 5<=args.minutes<=180 or not 64<=args.max_tokens<=384 or not 12<=args.cases<=120 or args.cases%6:
        raise ValueError("Invalid budget or case count")
    if args.command=="learn" and not 24<=args.steps<=300:raise ValueError("Invalid training steps")
    # Separate state; old V6 models, reports and registries are untouched.
    lab.ROOT=lab.ROOT.parent/"v7_foundation"
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        folder=lab.ROOT/"runs"/(args.command+"-"+uuid.uuid4().hex[:10]);folder.mkdir(parents=True)
        deadline=time.monotonic()+args.minutes*60
        report={"protocol":PROTOCOL,"command":args.command,"seed":args.seed,"budget_minutes":args.minutes,
                "max_tokens":args.max_tokens,"cases":args.cases,"complete":False,"models":{},
                "engine":{n:lab.sha(HERE.with_name(n)) for n in ("v7_lab.py","v7_data.py","grounded_audit.py","fast_research.py","fast_data.py")},
                "warning":"Procedural development experiment only; no public benchmark or RSI claim. Matched training steps are not equal token compute."}
        def save():lab.atomic(folder/"report.json",report)
        save()
        print("Evidence folder:",folder,flush=True)
        try:
            report["runtime"]={p:metadata.version(p) for p in ("mlx","mlx-lm","huggingface-hub")};save()
            if args.command=="qualify":
                suite=generate(args.seed,args.cases,transfer=True,level=1)
                lab.atomic(folder/"suite.json",suite)
                report["suite_sha256"]=lab.sha(folder/"suite.json");save()
                for key in args.models:
                    model,receipt=prepare_model(key,deadline)
                    result=evaluate(model,None,suite,folder,key,args,deadline)
                    report["models"][key]={"receipt":receipt,"system_message":system_message(key),"license_note":LICENSE_NOTES.get(key,"Verify upstream license before release"),**compact(result)};save()
            else:
                model,receipt=prepare_model(args.model,deadline)
                report["model"]=args.model;report["receipt"]=receipt;report["system_message"]=system_message(args.model);report["license_note"]=LICENSE_NOTES.get(args.model,"Verify upstream license before release")
                train_rows=generate(args.seed,240,level=1)
                valid=generate(args.seed+1,48,level=1,exclude=prompts(train_rows))
                dev=generate(args.seed+2,args.cases,transfer=True,level=1,exclude=prompts(train_rows+valid))
                hold=generate(args.seed+3,args.cases,transfer=True,level=2,exclude=prompts(train_rows+valid+dev))
                for name,rows in (("train",train_rows),("valid",valid),("dev",dev),("holdout",hold)):
                    lab.atomic(folder/(name+".json"),rows)
                report["datasets"]={n:lab.sha(folder/(n+".json")) for n in ("train","valid","dev","holdout")}
                report["steps"]=args.steps;report["candidates"]={};save()
                base=evaluate(model,None,dev,folder,"base-dev",args,deadline)
                report["base_dev"]=compact(base);save()
                # Predeclared 2x2 sweep: same initial weights, examples, steps and seed.
                recipes=[(reasoning,rate) for reasoning in (False,True) for rate in (1e-5,1e-4)]
                import random
                random.Random(args.seed).shuffle(recipes)
                report["run_order"]=[f"{'reasoning' if a else 'answer'}-{b:g}" for a,b in recipes];save()
                for reasoning,rate in recipes:
                    label=f"{'reasoning' if reasoning else 'answer'}-{rate:g}"
                    rec,seconds=train(model,folder/label,train_rows,valid,reasoning,rate,args,deadline)
                    res=evaluate(model,lab.verify_version(rec),dev,folder,label+"-dev",args,deadline)
                    report["candidates"][label]={"checkpoint":rec,"training_seconds":seconds,
                        "reasoning":reasoning,"learning_rate":rate,"dev":compact(res),"paired_vs_base":lab.paired(res,base)};save()
                # Selection uses development only. Compare best within each recipe family on an untouched harder suite.
                winners={}
                for reasoning in (False,True):
                    group=[(k,v) for k,v in report["candidates"].items() if v["reasoning"]==reasoning]
                    label,rec=max(group,key=lambda kv:(kv[1]["dev"]["scores"]["all"],-kv[1]["training_seconds"],kv[0]))
                    winners["reasoning" if reasoning else "answer"]=label
                report["selected"]=winners;save()
                final={"base":evaluate(model,None,hold,folder,"base-holdout",args,deadline)}
                for kind,label in winners.items():
                    final[kind]=evaluate(model,lab.verify_version(report["candidates"][label]["checkpoint"]),hold,folder,kind+"-holdout",args,deadline)
                report["holdout"]={k:compact(v) for k,v in final.items()}
                report["paired"]={"reasoning_vs_base":lab.paired(final["reasoning"],final["base"]),
                    "answer_vs_base":lab.paired(final["answer"],final["base"]),
                    "reasoning_vs_answer":lab.paired(final["reasoning"],final["answer"])}
                report["promotion"]="none; independent replication and broad regression tests required"
            report["complete"]=True;save()
        except BaseException as e:
            report["error"]=str(e);save();raise
        finally:
            print("Report:",folder/"report.json",flush=True)
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    for name in ("qualify","learn"):
        s=sub.add_parser(name);s.add_argument("--seed",type=int,default=1729)
        s.add_argument("--minutes",type=int,default=45 if name=="qualify" else 90)
        s.add_argument("--cases",type=int,default=48);s.add_argument("--max-tokens",type=int,default=192)
        if name=="qualify":s.add_argument("--models",nargs="+",choices=MODELS,default=DEFAULT_MODELS)
        else:s.add_argument("--model",choices=MODELS,default="1.5B");s.add_argument("--steps",type=int,default=150)
    w=sub.add_parser("_worker")
    for name in ("model-path","input","output"):w.add_argument("--"+name,required=True)
    w.add_argument("--adapter");w.add_argument("--system-message");w.add_argument("--seed",type=int,required=True);w.add_argument("--max-tokens",type=int,required=True)
    args=p.parse_args()
    if args.command=="_worker":worker(args)
    else:run(args)
if __name__=="__main__":main()
