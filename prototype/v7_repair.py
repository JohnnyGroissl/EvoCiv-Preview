"""V7.4 diagnostic: isolate continuation rate and instructional quality.

Four children of the same frozen founder; equal steps and replay, matched fresh
underlying problems, different lesson wording/traces. No global promotion.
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
import v7_school as school
from v7_data import FAMILIES,SUFFIX,generate
from v7_public import frozen_models,ROOT

PROTOCOL="v7-continuation-repair-v1"
RECIPES=(("legacy",1e-5),("legacy",2e-6),("explicit",1e-5),("explicit",2e-6))

def lessons(seed,count,exclude=()):
    """Pairs share the same underlying problem and exact answer."""
    if count%6 or count<6:raise ValueError("Balanced count required")
    rng=random.Random(seed);seen=set(exclude);legacy=[];explicit=[]
    for i in range(count):
        f=FAMILIES[i%6]
        for _ in range(2000):
            a,b,c=[rng.randint(2,32) for j in range(3)]
            x,y,z=[f"item-{j}" for j in rng.sample(range(1,10000),3)]
            w,v=["".join(rng.choices("abcdefghijklmnopqrstuvwxyz",k=7)) for j in range(2)]
            d=rng.randint(1,3)
            if f=="math":
                answer=a*b+c
                q=f"Calculate {a} times {b}, then add {c}."
                t=f"{a} * {b} = {a*b}; {a*b} + {c} = {answer}."
                q2=f"Multiply {b} by {a}. Increase the product by {c}. What is the result?"
                t2=t
            elif f=="ordering":
                answer=x
                q=f"{x} is ahead of {y}, which is ahead of {z}. Which is first?"
                t=f"The order from first to last is {x}, {y}, {z}."
                # Avoid training a shortcut that always selects the first-mentioned item.
                q2=(f"{y} comes later than {x}. {z} comes later than {y}. Name the earliest item."
                    if i%12==1 else f"{z} is behind {y}; {y} is behind {x}. Name the leading item.")
                t2=f"{x} comes before {y}. {y} comes before {z}. Therefore {x} comes before both."
            elif f=="strings":
                answer=w[:d]+v[-d:]
                q=f"Join the first {d} letters of {w} to the last {d} letters of {v}."
                t=f"The pieces are {w[:d]} and {v[-d:]}; joining them gives {answer}."
                q2=f"Read {d} letters starting at the left of {w}, then {d} letters ending at the right of {v}, in their original order. Concatenate them."
                t2=f"Left segment: {' '.join(w[:d])}. Right segment: {' '.join(v[-d:])}. In order these form {answer}."
            elif f=="state":
                answer=a;states=[];trace=[]
                for j in range(d):
                    intermediate=answer+b
                    trace.append(f"Round {j+1}: {answer} + {b} = {intermediate}; {intermediate} * 2 = {2*intermediate}.")
                    answer=2*intermediate;states.append(str(answer))
                q=f"Start at {a}; repeat {d} times: add {b}, then double. Return the final value."
                t="Successive values: "+", ".join(states)+"."
                q2=f"Begin with {a}. Each complete cycle consists of adding {b} and doubling the sum. Execute {d} complete cycles. What is left?"
                t2=" ".join(trace)
            elif f=="planning":
                answer=(a+b-1)//b
                q=f"Pack {a} objects into boxes of capacity {b}. What is the minimum number of boxes?"
                t=f"{a}//{b} = {a//b} with remainder {a%b}; round up if remainder is nonzero."
                q2=f"There are {a} packages and each container holds at most {b}. Find the smallest number of containers required."
                t2=f"Divide the total {a} by capacity {b}: {a//b} full groups and {a%b} remaining. Add {int(a%b!=0)} extra group, giving {answer}."
            else:
                answer=x if (a+b)%2==0 else y
                q=f"Return {x} if {a}+{b} is even, otherwise return {y}."
                t=f"The sum is {a+b}, which is {'even' if (a+b)%2==0 else 'odd'}."
                q2=f"Choose between {y} (odd) and {x} (even) according to the parity of {b} plus {a}. Which item is selected?"
                t2=f"{b}+{a}={a+b}. This is {'even' if (a+b)%2==0 else 'odd'}, so choose {answer}."
            p,p2=q+SUFFIX,q2+SUFFIX
            if p in seen or p2 in seen:continue
            seen.update((p,p2))
            legacy.append({"id":i,"family":f,"prompt":p,"answer":str(answer),"reasoning":t})
            explicit.append({"id":i,"family":f,"prompt":p2,"answer":str(answer),"reasoning":t2})
            break
        else:raise RuntimeError("Lesson pool exhausted")
    return legacy,explicit

def build_plan(seed,cases,history,exclude):
    seen=set(exclude)
    def take(offset,n,level):
        rows=generate(seed+offset,n,transfer=True,level=level,exclude=seen)
        seen.update(v7.prompts(rows));return rows
    def mixed(offset):
        rows=[{**r,"school_level":level} for j,level in enumerate((1,2))
              for r in take(offset+j,cases//2,level)]
        return [{**r,"id":i} for i,r in enumerate(rows)]
    screen=mixed(1);confirm=mixed(3);final=mixed(5)
    legacy,explicit=lessons(seed+7,120,seen)
    seen.update(v7.prompts(legacy+explicit))
    valid_legacy,valid_explicit=lessons(seed+8,48,seen)
    replay=school.stratified(history,{f:20 for f in FAMILIES},seed+9)
    data={}
    for name,fresh,valid in (("legacy",legacy,valid_legacy),("explicit",explicit,valid_explicit)):
        train=fresh+replay;random.Random(seed+10).shuffle(train)
        data[name]={"train":train,"valid":valid}
    return {"screen":screen,"confirm":confirm,"final":final,"data":data}

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 60<=args.cases<=240 or args.cases%12 or not 24<=args.steps<=300 or not 5<=args.minutes<=180 or not 64<=args.max_tokens<=384:
        raise ValueError("Invalid experiment budget")
    if not args.founder.startswith("learn-") or not args.founder[6:].isalnum():raise ValueError("Invalid founder")
    lab.ROOT=ROOT
    with lab.exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        source=ROOT/"runs"/args.founder
        original,records=frozen_models(source,"smol3B")
        founder=records["reasoning"];parent=lab.verify_version(founder)
        source_hash=lab.sha(source/"report.json")
        history=lab.read(source/"train.json")
        excluded=set()
        for name in ("train","valid","dev","holdout"):excluded.update(v7.prompts(lab.read(source/(name+".json"))))
        # Exclude all exposed prompts in the failed school trial when supplied.
        if args.exclude_school:
            if not args.exclude_school.startswith("school-") or not args.exclude_school[7:].isalnum():raise ValueError("Invalid school ID")
            old=ROOT/"school_trials"/args.exclude_school
            prior=lab.read(old/"report.json");oldplan=old/"plan.json"
            if not prior or lab.sha(oldplan)!=prior["plan_sha256"]:raise ValueError("Old school plan mismatch")
            plan=lab.read(oldplan)
            for rows in list(plan["final"].values())+[rows for stage in plan["generations"] for rows in stage.values()]:
                excluded.update(v7.prompts(rows))
        folder=ROOT/"repair_trials"/("repair-"+uuid.uuid4().hex[:10]);folder.mkdir(parents=True)
        report={"protocol":PROTOCOL,"complete":False,"founder_run":args.founder,"founder":founder,
                "founder_report_sha256":source_hash,"excluded_school":args.exclude_school,
                "seed":args.seed,"steps":args.steps,"cases":args.cases,"max_tokens":args.max_tokens,
                "budget_minutes":args.minutes,"candidates":{},
                "warning":"Diagnostic factorial comparison; related procedural tasks, exact prompt exclusion only. Both arms use 50% replay; no isolated replay-effect estimate. Matched steps, not equal token compute. Final suite unused for selection. No global promotion.",
                "engine":{p.name:lab.sha(p) for p in (Path(__file__),v7.HERE,Path(school.__file__),Path(lab.__file__),Path(v7.__file__).with_name("v7_data.py"))}}
        def save():lab.atomic(folder/"report.json",report)
        save();print("Repair evidence:",folder,flush=True)
        try:
            report["runtime"]={p:metadata.version(p) for p in ("mlx","mlx-lm")}
            model,receipt=v7.prepare_model("smol3B",deadline)
            if receipt!=original["receipt"]:raise ValueError("Founder base mismatch")
            report["receipt"]=receipt
            plan=build_plan(args.seed,args.cases,history,excluded)
            lab.atomic(folder/"plan.json",plan);report["plan_sha256"]=lab.sha(folder/"plan.json");save()
            base=v7.evaluate(model,parent,plan["screen"],folder,"parent-screen",args,deadline)
            report["parent_screen"]=v7.compact(base);save()
            order=list(RECIPES);random.Random(args.seed).shuffle(order)
            report["order"]=[f"{kind}-{rate:g}" for kind,rate in order];save()
            for kind,rate in order:
                name=f"{kind}-{rate:g}";data=plan["data"][kind]
                rec,elapsed=v7.train(model,folder/name,data["train"],data["valid"],True,rate,args,deadline,parent=founder)
                res=v7.evaluate(model,lab.verify_version(rec),plan["screen"],folder,name+"-screen",args,deadline)
                report["candidates"][name]={"kind":kind,"rate":rate,"checkpoint":rec,"training_seconds":elapsed,
                    "screen":v7.compact(res),"screen_gate":school.gate(res,base)};save()
            # Select exactly one candidate on screening accuracy, subject to retention.
            eligible=[(name,c) for name,c in report["candidates"].items() if c["screen_gate"]["passed"]]
            report["selected"]=None
            if eligible:
                name,c=max(eligible,key=lambda kv:(kv[1]["screen"]["scores"]["all"],kv[0]))
                report["selected"]=name;save()
                p=v7.evaluate(model,parent,plan["confirm"],folder,"parent-confirm",args,deadline)
                child=v7.evaluate(model,lab.verify_version(c["checkpoint"]),plan["confirm"],folder,"child-confirm",args,deadline)
                report["confirmation"]={"parent":v7.compact(p),"child":v7.compact(child),"gate":school.gate(child,p)};save()
                if report["confirmation"]["gate"]["passed"]:
                    p=v7.evaluate(model,parent,plan["final"],folder,"parent-final",args,deadline)
                    child=v7.evaluate(model,lab.verify_version(c["checkpoint"]),plan["final"],folder,"child-final",args,deadline)
                    report["final"]={"parent":v7.compact(p),"child":v7.compact(child),"gate":school.gate(child,p)};save()
            if lab.sha(source/"report.json")!=source_hash:raise ValueError("Founder report changed")
            lab.verify_version(founder);report["complete"]=True;save()
        except BaseException as e:
            report["error"]=str(e);save();raise
        finally:print("Repair report:",folder/"report.json",flush=True)
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--founder",required=True);p.add_argument("--exclude-school")
    p.add_argument("--steps",type=int,default=150);p.add_argument("--cases",type=int,default=120)
    p.add_argument("--seed",type=int,default=65011);p.add_argument("--max-tokens",type=int,default=192)
    p.add_argument("--minutes",type=int,default=90)
    run(p.parse_args())
if __name__=="__main__":main()
