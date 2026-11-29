"""V7.3: controlled cumulative learning, not autonomous RSI.

Two lineages inherit verified adapters from the same founder. Both receive
matched step budgets and replay; only fresh curriculum selection differs.
No public benchmark or final test is used for decisions.
"""
import argparse
import importlib.metadata as metadata
import json
import platform
import random
import sys
import time
import uuid
from pathlib import Path
import fast_research as lab
import v7_lab as v7
from v7_data import FAMILIES,generate
from v7_public import frozen_models,ROOT

PROTOCOL="v7-school-cumulative-v1"
RATE=1e-5
ARMS=("adaptive","balanced")

def stratified(pool,counts,seed):
    rng=random.Random(seed);selected=[]
    for f in FAMILIES:
        group=[r for r in pool if r["family"]==f]
        if len(group)<counts[f]:raise ValueError("Insufficient curriculum: "+f)
        selected.extend(rng.sample(group,counts[f]))
    rng.shuffle(selected)
    return selected

def curriculum(pool,history,scores,seed,adaptive):
    weak=sorted(FAMILIES,key=lambda f:(scores[f],f))[:3]
    counts={f:(48 if f in weak else 12) if adaptive else 30 for f in FAMILIES}
    fresh=stratified(pool,counts,seed)
    replay=stratified(history,{f:10 for f in FAMILIES},seed+1)
    data=fresh+replay
    if len({r["prompt"] for r in data})!=240:raise ValueError("Duplicate training prompts")
    random.Random(seed+2).shuffle(data)
    return data,{"fresh_counts":counts,"replay_count":len(replay),"weak_families":weak}

def gate(candidate,parent):
    pair=lab.paired(candidate,parent)
    deltas={f:candidate["scores"][f]-parent["scores"][f] for f in FAMILIES}
    # Two independent gates; no promotion merely to keep the lineage moving.
    passed=(pair["delta"]>=.05 and pair["p_one_sided"]<=.05 and
            min(deltas.values())>=-.15-1e-9)
    retention=[i for i,r in enumerate(candidate["rows"]) if r.get("school_level")==1]
    retention_delta=(sum(int(candidate["rows"][i]["correct"])-int(parent["rows"][i]["correct"]) for i in retention)/len(retention)) if retention else None
    passed=passed and (retention_delta is None or retention_delta>=-.05-1e-9)
    return {"passed":passed,"paired":pair,"family_deltas":deltas,"retention_delta":retention_delta}

def plan(seed,rounds,cases,excluded):
    seen=set(excluded)
    def take(offset,n,level,transfer=False):
        rows=generate(seed+offset,n,level=level,transfer=transfer,exclude=seen)
        seen.update(v7.prompts(rows));return rows
    # Final suites are fixed first and never used for decisions.
    final={"retention":take(1,cases,1,True),"transfer":take(2,cases,3,True)}
    def mixed(offset,level):
        rows=[{**r,"school_level":l} for j,l in enumerate((1,level)) for r in take(offset+j,cases//2,l,True)]
        return [{**r,"id":i} for i,r in enumerate(rows)]
    generations=[]
    for g in range(rounds):
        k=100*(g+1);level=min(3,2+g)
        generations.append({"probe":take(k+1,60,level,True),
            "pool":take(k+2,360,level),
            "valid":take(k+3,48,level),
            "screen":mixed(k+4,level),
            "confirm":mixed(k+6,level)})
    return final,generations

def evaluate_pair(model,records,suite,folder,prefix,args,deadline):
    results={}
    for name,rec in records.items():
        results[name]=v7.evaluate(model,lab.verify_version(rec),suite,folder,prefix+"-"+name,args,deadline)
    return results

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 1<=args.rounds<=5 or not 24<=args.steps<=300 or not 60<=args.cases<=120 or args.cases%12:
        raise ValueError("Invalid generation budget")
    if not 5<=args.minutes<=180 or not 64<=args.max_tokens<=384:raise ValueError("Invalid time/token budget")
    if not args.founder.startswith("learn-") or not args.founder[6:].isalnum():
        raise ValueError("Use a completed learn-* run ID")
    lab.ROOT=ROOT
    with lab.exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        source=ROOT/"runs"/args.founder
        original,records=frozen_models(source,args.model)
        founder=records["reasoning"]
        recipe=original["candidates"][original["selected"]["reasoning"]]
        if recipe["learning_rate"]!=RATE:raise ValueError("Founder must use confirmed low-rate reasoning recipe")
        lab.verify_version(founder)
        source_hash=lab.sha(source/"report.json")
        history=lab.read(source/"train.json")
        excluded=set()
        for name in ("train","valid","dev","holdout"):excluded.update(v7.prompts(lab.read(source/(name+".json"))))
        folder=ROOT/"school_trials"/("school-"+uuid.uuid4().hex[:10]);folder.mkdir(parents=True)
        report={"protocol":PROTOCOL,"complete":False,"seed":args.seed,"rounds":args.rounds,"cases":args.cases,
                "steps":args.steps,"max_tokens":args.max_tokens,"budget_minutes":args.minutes,
                "founder_run":args.founder,"founder_report_sha256":source_hash,"founder":founder,
                "model":args.model,"rate":RATE,"generations":[],"lineages":{a:founder for a in ARMS},
                "warning":"Related procedural families; exact prompt exclusion, not semantic independence. Matched steps/examples, not equal token compute. No autonomous research or global promotion.",
                "engine":{p.name:lab.sha(p) for p in (Path(__file__),v7.HERE,Path(v7.__file__).with_name("v7_data.py"),Path(lab.__file__))}}
        def save():lab.atomic(folder/"report.json",report)
        save();print("School evidence:",folder,flush=True)
        try:
            report["runtime"]={p:metadata.version(p) for p in ("mlx","mlx-lm")}
            model,receipt=v7.prepare_model(args.model,deadline)
            if receipt!=original["receipt"]:raise ValueError("Founder base revision mismatch")
            report["receipt"]=receipt
            finals,stages=plan(args.seed,args.rounds,args.cases,excluded)
            lab.atomic(folder/"plan.json",{"final":finals,"generations":stages})
            report["plan_sha256"]=lab.sha(folder/"plan.json");save()
            histories={a:list(history) for a in ARMS}
            parents={a:founder for a in ARMS}
            for i,stage in enumerate(stages,1):
                lab.check(deadline)
                gfolder=folder/f"generation-{i}";gfolder.mkdir()
                order=list(ARMS);random.Random(args.seed+i).shuffle(order)
                item={"generation":i,"order":order,"arms":{}}
                report["generations"].append(item);save()
                for arm in order:
                    target=gfolder/arm;target.mkdir()
                    parent=parents[arm];seed=args.seed+1000*i
                    probe=v7.evaluate(model,lab.verify_version(parent),stage["probe"],target,"probe",args,deadline)
                    data,selection=curriculum(stage["pool"],histories[arm],probe["scores"],seed,arm=="adaptive")
                    lab.atomic(target/"selected.json",data)
                    rec,seconds=v7.train(model,target/"candidate",data,stage["valid"],True,RATE,args,deadline,parent=parent)
                    entry={"parent":parent,"candidate":rec,"training_seconds":seconds,"selection":selection,
                           "training_sha256":lab.sha(target/"selected.json"),"probe":v7.compact(probe),"accepted":False}
                    item["arms"][arm]=entry;save()
                    screen=evaluate_pair(model,{"parent":parent,"candidate":rec},stage["screen"],target,"screen",args,deadline)
                    entry["screen"]=gate(screen["candidate"],screen["parent"])
                    entry["screen_scores"]={k:v7.compact(v) for k,v in screen.items()};save()
                    if entry["screen"]["passed"]:
                        confirm=evaluate_pair(model,{"parent":parent,"candidate":rec},stage["confirm"],target,"confirm",args,deadline)
                        entry["confirm"]=gate(confirm["candidate"],confirm["parent"])
                        entry["confirm_scores"]={k:v7.compact(v) for k,v in confirm.items()}
                        if entry["confirm"]["passed"]:
                            parents[arm]=rec;entry["accepted"]=True
                            known=v7.prompts(histories[arm])
                            histories[arm].extend(r for r in data if r["prompt"] not in known)
                            report["lineages"][arm]=rec
                    save()
            report["final"]={}
            for name,suite in finals.items():
                rows=evaluate_pair(model,{"base":None,"founder":founder,**parents},suite,folder,"final-"+name,args,deadline)
                report["final"][name]={"scores":{k:v7.compact(v) for k,v in rows.items()},
                    "adaptive_vs_founder":lab.paired(rows["adaptive"],rows["founder"]),
                    "balanced_vs_founder":lab.paired(rows["balanced"],rows["founder"]),
                    "adaptive_vs_balanced":lab.paired(rows["adaptive"],rows["balanced"])}
                save()
            if lab.sha(source/"report.json")!=source_hash:raise ValueError("Founder report changed")
            lab.verify_version(founder)
            report["complete"]=True;save()
        except BaseException as e:
            report["error"]=str(e);save();raise
        finally:print("School report:",folder/"report.json",flush=True)
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--founder",required=True);p.add_argument("--model",choices=v7.MODELS,default="smol3B")
    p.add_argument("--rounds",type=int,default=3);p.add_argument("--steps",type=int,default=150)
    p.add_argument("--cases",type=int,default=120);p.add_argument("--seed",type=int,default=41041)
    p.add_argument("--max-tokens",type=int,default=192);p.add_argument("--minutes",type=int,default=90)
    run(p.parse_args())
if __name__=="__main__":main()
