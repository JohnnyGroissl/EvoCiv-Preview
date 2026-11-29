"""Audit weights without training or changing the champion registry."""
import argparse
import json
import os
from pathlib import Path
import random
import re
import secrets
import subprocess
import sys
import time
import uuid
import fast_research as lab
from fast_data import normalize

FAMILIES=("multi_step_math","deduction","string_transform","code_state","rule_application","instruction_composition")

def make_suite(seed,count=48,exclude=()):
    if count<6 or count%6: raise ValueError("Case count must be a positive multiple of six")
    rng=random.Random(seed)
    rows=[]; seen=set(exclude); retries=0
    while len(rows)<count:
        retries+=1
        if retries>count*200: raise RuntimeError("Could not generate unique evaluation cases")
        i=len(rows)
        f=FAMILIES[i%6]
        a,b,c=[rng.randrange(3,250) for _ in range(3)]
        x,y,z=rng.sample(["ivory","violet","olive","silver","copper","black","orange","white","bronze","yellow","purple","scarlet","indigo","green","azure","maroon","crimson","magenta","turquoise","lavender","saffron","charcoal","emerald","coral","amber","peach","teal","ochre","cream","gold","platinum","navy"],3)
        if f=="multi_step_math":
            b=min(b,3*a)
            q=f"Three baskets each contain {a} apples. Remove {b} apples in total, then add {c}. How many remain?"
            ans=str(3*a-b+c)
        elif f=="deduction":
            n,m,k=rng.sample([f"Person-{i}" for i in range(1,201)],3)
            if rng.choice([True,False]):
                q=f"{n} is older than {m}. {k} is younger than {m}. Who is oldest?"
                ans=n
            else:
                q=f"{m} is older than {n}. {k} is younger than {n}. Who is youngest?"
                ans=k
        elif f=="string_transform":
            u,v=rng.randint(1,4),rng.randint(1,4)
            q=f"Take the first {u} letters of {x}, then append the last {v} letters of {y}. What string results?"
            ans=x[:u]+y[-v:]
        elif f=="code_state":
            q=f"In Python, s = 0. Then for i in range(1, 4): s += {a} * i. Finally s -= {b}. What is s?"
            ans=str(6*a-b)
        elif f=="rule_application":
            q=f"A machine outputs {x} when an integer is even, otherwise {y}. You enter {a}+{b}. What is the output?"
            ans=x if (a+b)%2==0 else y
        else:
            q=f"Consider {x}, {y}, {z}. Reverse their order, then remove the middle word. Return the first remaining word."
            ans=z
        prompt=q+" Give only the final answer."
        if prompt in seen: continue
        seen.add(prompt)
        rows.append({"id":i,"family":f,"prompt":prompt,"answer":ans})
    return rows

def format_tolerant(output,answer):
    if normalize(output)==normalize(answer): return True
    text=output.strip()
    markers=list(re.finditer(r"(?im)^\s*(?:final answer|answer|result)\s*:\s*(.+?)\s*$",text))
    if len(markers)==1:
        if text[markers[0].end():].strip(): return False
        text=markers[0].group(1)
    elif markers: return False
    else: text=re.sub(r"(?i)^(?:the (?:final )?(?:answer|result|output) is|it is)\s+","",text)
    text=text.strip().strip(chr(96)).strip().strip("*").strip().rstrip(".!").strip()
    return text.casefold()==str(answer).strip().casefold()

def summarize(rows):
    def stats(items):
        return {"n":len(items),"strict":sum(x["strict"] for x in items)/len(items),
                "format_tolerant":sum(x["tolerant"] for x in items)/len(items),
                "sample_pass_at_k":sum(x["sample_pass"] for x in items)/len(items)}
    return {"all":stats(rows),**{f:stats([r for r in rows if r["family"]==f]) for f in sorted(set(r["family"] for r in rows))}}

def historical(folder):
    result={}
    for phase in ("eval","confirm"):
        models={}
        for model in ("parent","control","candidate"):
            p=folder/(model+"_"+phase+".json")
            if not p.is_file(): continue
            rows=lab.read(p).get("rows",[])
            if not rows: continue
            models[model]={"n":len(rows),"strict":sum(normalize(x["output"])==normalize(x["answer"]) for x in rows)/len(rows),
                           "format_tolerant":sum(format_tolerant(x["output"],x["answer"]) for x in rows)/len(rows)}
        if models: result[phase]=models
    advice=lab.read(folder/"advice.json",[])
    valid=sum(str(v.get("output","")).strip().lower().rstrip(".") in lab.RECIPES for v in advice)
    return {"scores":result,"valid_advisor_votes":valid,"advisor_votes":len(advice)}

def evaluate_worker(args):
    import mlx.core as mx
    from mlx_lm import load,generate
    from mlx_lm.sample_utils import make_sampler
    kw={"adapter_path":args.adapter} if args.adapter else {}
    model,tokenizer=load(args.model,**kw)
    suite=json.loads(Path(args.suite).read_text())
    greedy=make_sampler(temp=0.0); sampled=make_sampler(temp=0.7)
    rows=[]
    for i,r in enumerate(suite):
        prompt=tokenizer.apply_chat_template([{"role":"user","content":r["prompt"]}],tokenize=False,add_generation_prompt=True)
        out=generate(model,tokenizer,prompt=prompt,max_tokens=48,sampler=greedy).strip()
        draws=[]
        for k in range(args.samples):
            mx.random.seed((args.seed+i*1009+k)%2147483647)
            draws.append(generate(model,tokenizer,prompt=prompt,max_tokens=48,sampler=sampled).strip())
        rows.append({**r,"output":out,"samples":draws,"strict":normalize(out)==normalize(r["answer"]),
                     "tolerant":format_tolerant(out,r["answer"]),
                     "sample_pass":any(format_tolerant(x,r["answer"]) for x in draws)})
        print(f"Case {i+1}/{len(suite)}",flush=True)
    lab.atomic(Path(args.output),{"scores":summarize(rows),"rows":rows})

def run_audit(args):
    if sys.platform!="darwin": raise RuntimeError("Run on Apple Silicon macOS")
    if not 1<=args.samples<=8 or not 5<=args.minutes<=180: raise ValueError("Invalid audit limits")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        model=lab.ROOT/"base"
        receipt=lab.read(lab.ROOT/"base.json")
        if not receipt or lab.manifest(model)!=receipt["files"]: raise RuntimeError("Base model is missing or failed integrity verification")
        if getattr(args,"grounded",False):
            from three_loop import record
            rec=record("champion.json")
        else: rec=lab.read(lab.ROOT/"champion.json")
        if not rec: raise RuntimeError("No promoted checkpoint to audit")
        adapter=lab.verify_version(rec)
        run=Path(rec["evidence"]).parent
        folder=lab.ROOT/"audits"/uuid.uuid4().hex[:12]; folder.mkdir(parents=True)
        seed=args.seed if args.seed is not None else secrets.randbits(31)
        suite=folder/"suite.json"; lab.atomic(suite,make_suite(seed,args.cases))
        deadline=time.monotonic()+args.minutes*60
        report={"champion":rec["id"],"base_revision":receipt.get("revision"),"seed":seed,"samples":args.samples,
                "suite_sha256":lab.sha(suite),"historical":historical(run),"models":{},
                "warning":"Exploratory procedural transfer audit, not a secure final holdout or broad intelligence benchmark."}
        lab.atomic(folder/"report.json",report)
        comparisons=[("base",None),("champion",adapter)]
        control=run/"control"/"adapter"
        control_meta=lab.read(run/"control"/"training.json")
        if control.is_dir() and control_meta and lab.manifest(control)==control_meta["files"]:
            comparisons.append(("original_control",control))
        for name,weights in comparisons:
            remaining=deadline-time.monotonic()
            if remaining<=0: raise TimeoutError("Audit deadline exhausted")
            out=folder/(name+".json")
            cmd=[sys.executable,str(Path(__file__).resolve()),"_worker","--model",str(model),"--suite",str(suite),
                 "--output",str(out),"--samples",str(args.samples),"--seed",str(seed)]
            if weights: cmd+=["--adapter",str(weights)]
            print(f"Auditing {name}",flush=True)
            lab.child(cmd,folder/(name+".log"),deadline)
            report["models"][name]=lab.read(out)["scores"]
            lab.atomic(folder/"report.json",report)
        print(json.dumps(report,indent=2))
        print("Report:",folder/"report.json")

def main():
    p=argparse.ArgumentParser()
    subs=p.add_subparsers(dest="command",required=True)
    run=subs.add_parser("run"); run.add_argument("--cases",type=int,choices=[24,48,72,96],default=48)
    run.add_argument("--samples",type=int,default=4); run.add_argument("--minutes",type=int,default=45)
    run.add_argument("--seed",type=int);run.add_argument("--grounded",action="store_true")
    w=subs.add_parser("_worker")
    for k in ("model","suite","output"): w.add_argument("--"+k,required=True)
    w.add_argument("--adapter"); w.add_argument("--samples",type=int,required=True); w.add_argument("--seed",type=int,required=True)
    a=p.parse_args()
    if a.command=="run": run_audit(a)
    else: evaluate_worker(a)
if __name__=="__main__": main()
