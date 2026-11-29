"""Paired, wall-clock-budgeted civilization vs single-model experiment.

An isolated trial; neither arm may write the user's live model registries.
Wall-clock time is a practical local-resource proxy, not measured GPU FLOPs.
"""
import argparse
import json
import platform
import random
import signal
import sys
import time
import uuid
from pathlib import Path

import civilization as civ
import fast_research as lab
from fast_data import cases
from learning_data import FAMILIES,eval_suite,make_training
from three_loop import train

PROTOCOL="paired-wall-clock-v3-expanded-holdout"
WARNING="Equal allocated wall-clock time, not equal realized GPU FLOPs or token counts. Setup and final evaluation excluded from both arms. Partial trials are not evidence of superiority."

def root():return lab.ROOT/"compute_trials"

def initial_state(parent):
    return {"agents":{},"student":None,"initial_parent":parent,"initialized":True,"epochs":{},"replay":[]}

def baseline_epoch(model,state,folder,seed,steps,deadline,commit_fn):
    """Strong no-peer comparator: probe weaknesses, train, verify, retain or reject."""
    state={**state,"epochs":dict(state["epochs"])}
    old=state["student"] or state["initial_parent"]
    adapter=lab.verify_version(old)
    bank=state["replay"]
    questions=civ.pool(seed,FAMILIES,48,{r["prompt"] for r in bank})
    probe=civ.evaluate(model,adapter,questions,folder,"probe",seed,deadline)
    correct={r["id"]:r["correct"] for r in probe["rows"]}
    rng=random.Random(seed)
    selected=[]
    for family in FAMILIES:
        group=[r for r in questions if r["family"]==family]
        rng.shuffle(group)
        selected.extend(sorted(group,key=lambda r:correct[r["id"]])[:4])
    replay=rng.sample(bank,min(6,len(bank)))
    replay+=cases(seed+10,12-len(replay))
    rows=make_training(selected,seed,[],replay)
    lab.atomic(folder/"curriculum.json",{"selected":selected,"replay":replay})
    candidate,meta=train(model,adapter,folder,rows,seed,steps,deadline)
    exclude={r["prompt"] for r in questions+replay+bank}
    suite=eval_suite(seed+1,48,exclude)
    p=civ.evaluate(model,adapter,suite,folder,"parent",seed,deadline)
    c=civ.evaluate(model,candidate,suite,folder,"candidate",seed,deadline)
    gate=civ.specialist_gate(c,p)
    report={"epoch":folder.name,"complete":False,"accepted":False,"gate":gate,
            "train_seconds":meta["elapsed_seconds"],"seed":seed,"steps":steps}
    if gate["passed"]:
        fresh=eval_suite(seed+2,72,exclude|{r["prompt"] for r in suite})
        pp=civ.evaluate(model,adapter,fresh,folder,"confirm_parent",seed,deadline)
        cc=civ.evaluate(model,candidate,fresh,folder,"confirm_candidate",seed,deadline)
        report["confirmation"]=civ.specialist_gate(cc,pp)
        if report["confirmation"]["passed"]:
            state["student"]=civ.checkpoint(folder.name+"-student",candidate,old,cc["scores"],folder)
            saved={r["prompt"]:r for r in bank+selected}
            state["replay"]=list(saved.values())[-120:]
            report["accepted"]=True
    state["epochs"][folder.name]={"student":report["accepted"]}
    lab.atomic(folder/"report.json",report)
    commit_fn(state)
    report["complete"]=True
    lab.atomic(folder/"report.json",report)
    return state,report

def run_arm(model,parent,folder,arm,seed,steps,budget):
    folder.mkdir(parents=True)
    state=initial_state(parent)
    def commit(s):lab.atomic(folder/"state.json",s)
    commit(state)
    start=time.monotonic()
    deadline=start+budget
    runner=civ.run_epoch if arm=="civilization" else baseline_epoch
    count=0
    # Same seed stream for both arms. Epoch cost can differ, so counts can differ.
    rng=random.Random(seed)
    timed_out=False
    while time.monotonic()<deadline:
        ep=folder/("epoch-"+str(count+1));ep.mkdir()
        try:
            lab.check(deadline)
            lab.status(stage=f"Compute trial: {arm}, epoch {count+1}")
            state,report=runner(model,state,ep,rng.randrange(2**31-1000),steps,deadline,commit)
            count+=1
        except TimeoutError:
            timed_out=True
            break
    # Load only committed state; incomplete candidate weights never become the final model.
    state=lab.read(folder/"state.json")
    elapsed=time.monotonic()-start
    result={"arm":arm,"allocated_seconds":budget,"elapsed_seconds":elapsed,
            "completed_epochs":len(state["epochs"]),"deadline_reached":timed_out or elapsed>=budget,
            "student":state["student"] or state["initial_parent"],
            "accepted_student_updates":sum(bool(x.get("student")) for x in state["epochs"].values())}
    lab.atomic(folder/"arm.json",result)
    return result

def all_prompts(folder):
    """Exclude all earlier observed or trained prompts, even incomplete epochs."""
    found=set()
    def visit(obj):
        if isinstance(obj,dict):
            if isinstance(obj.get("prompt"),str):found.add(obj["prompt"])
            if obj.get("role")=="user" and isinstance(obj.get("content"),str):found.add(obj["content"])
            for value in obj.values():visit(value)
        elif isinstance(obj,list):
            for value in obj:visit(value)
    for path in folder.rglob("*.json"):
        visit(lab.read(path))
    for path in folder.rglob("*.jsonl"):
        for line in path.read_text().splitlines():
            if line.strip():visit(json.loads(line))
    return found

def compare(results):
    c=results["civilization"];b=results["baseline"];p=results["initial"]
    return {"civilization_vs_baseline":lab.paired(c,b),"civilization_vs_initial":lab.paired(c,p),
            "baseline_vs_initial":lab.paired(b,p),"scores":{k:r["scores"] for k,r in results.items()},
            "strict":{k:r["strict"] for k,r in results.items()}}

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 5<=args.arm_minutes<=75 or not 5<=args.eval_minutes<=30 or not 8<=args.steps<=100:
        raise ValueError("Invalid compute trial budget")
    if 2*args.arm_minutes+args.eval_minutes>180:raise ValueError("Trial allocation exceeds three hours")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        folder=root()/("trial-"+uuid.uuid4().hex[:12]);folder.mkdir(parents=True)
        seed=args.seed if args.seed is not None else random.SystemRandom().randrange(2**31-1000)
        order=["civilization","baseline"];random.Random(seed).shuffle(order)
        report={"protocol":PROTOCOL,"id":folder.name,"seed":seed,"order":order,"steps_per_update":args.steps,
                "warning":WARNING,"complete":False,"arms":{},"initial":None}
        lab.atomic(folder/"report.json",report)
        lab.status(state="running",stage="Preparing compute trial",started=time.time(),round=0,rounds=3,
                   minutes=2*args.arm_minutes+args.eval_minutes,error=None,worker_log=None)
        try:
            model=lab.setup(time.monotonic()+600)
            parent=None
            if args.inherit_v4:
                from three_loop import record
                parent=record("champion.json")
                if not parent:raise RuntimeError("No V4 champion to inherit")
            lab.verify_version(parent)
            report["initial"]=parent
            report["base_receipt"]=lab.read(lab.ROOT/"base.json")
            report["engine_sha256"]={name:lab.sha(Path(__file__).with_name(name)) for name in ("compute_trial.py","civilization.py","three_loop.py","learning_data.py","grounded_audit.py","learning_worker.py","fast_research.py","evolution_policy.py")}
            report["allocation"]={"arm_minutes":args.arm_minutes,"evaluation_minutes":args.eval_minutes,"setup_limit_minutes":10}
            lab.atomic(folder/"report.json",report)
            for i,arm in enumerate(order):
                lab.status(round=i+1,stage="Compute trial: "+arm)
                report["arms"][arm]=run_arm(model,parent,folder/arm,arm,seed,args.steps,args.arm_minutes*60)
                lab.atomic(folder/"report.json",report)
            lab.status(round=3,stage="Compute trial: fresh final evaluation")
            deadline=time.monotonic()+args.eval_minutes*60
            # Draw only after both arms have finished. Never pass this suite into training.
            holdout_seed=random.SystemRandom().randrange(2**31-1000)
            suite=eval_suite(holdout_seed,96,all_prompts(folder))
            lab.atomic(folder/"final_suite.json",suite)
            report["holdout_seed"]=holdout_seed
            report["holdout_sha256"]=lab.sha(folder/"final_suite.json")
            results={}
            for name,rec in [("initial",parent)]+[(a,report["arms"][a]["student"]) for a in order]:
                lab.check(deadline)
                results[name]=civ.evaluate(model,lab.verify_version(rec),suite,folder,"final_"+name,seed,deadline)
            report.update(comparison=compare(results),complete=True)
            report["both_arms_completed_epochs"]=all(a["completed_epochs"]>0 for a in report["arms"].values())
            report["both_arms_accepted_student_updates"]=all(a["accepted_student_updates"]>0 for a in report["arms"].values())
            lab.atomic(folder/"report.json",report)
            lab.status(state="completed",stage="idle",worker_log=None)
            print(json.dumps(report,indent=2))
        except (InterruptedError,KeyboardInterrupt):
            report["error"]="Stopped";lab.atomic(folder/"report.json",report)
            lab.status(state="stopped",stage="idle",worker_log=None)
        except Exception as e:
            report["error"]=str(e);lab.atomic(folder/"report.json",report)
            lab.status(state="timeout" if isinstance(e,TimeoutError) else "failed",stage="idle",worker_log=None,error=str(e))
            raise

def recover(args):
    """Resume only final evaluation of a completed pair, preserving original evidence."""
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 5<=args.eval_minutes<=30:raise ValueError("Invalid evaluation budget")
    if not args.trial.startswith("trial-") or not args.trial[6:].isalnum():
        raise ValueError("Invalid trial ID")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        folder=root()/args.trial
        original=lab.read(folder/"report.json")
        if not original or original.get("complete") or set(original.get("arms",{}))!={"baseline","civilization"}:
            raise ValueError("Recovery requires an incomplete report with both finished arms")
        for name,arm in original["arms"].items():
            if arm!=lab.read(folder/name/"arm.json"):raise ValueError("Arm report mismatch: "+name)
            state=lab.read(folder/name/"state.json")
            if arm["student"]!=(state["student"] or state["initial_parent"]) or arm["completed_epochs"]!=len(state["epochs"]):
                raise ValueError("Committed state mismatch: "+name)
        model=lab.ROOT/"base";receipt=lab.read(lab.ROOT/"base.json")
        if receipt!=original["base_receipt"] or lab.manifest(model)!=receipt["files"]:raise ValueError("Base revision mismatch")
        records={"initial":original["initial"],**{name:arm["student"] for name,arm in original["arms"].items()}}
        adapters={name:lab.verify_version(rec) for name,rec in records.items()}
        out=folder/"expanded-holdout-recovery"
        out.mkdir(exist_ok=True)
        rp=out/"report.json";sp=out/"suite.json"
        report=lab.read(rp)
        source_hash=lab.sha(folder/"report.json")
        engine={name:lab.sha(Path(__file__).with_name(name)) for name in ("compute_trial.py","grounded_audit.py","learning_data.py","fast_data.py","civilization.py","learning_worker.py","fast_research.py")}
        if report:
            if report["original_report_sha256"]!=source_hash or report["engine_sha256"]!=engine or report["suite_sha256"]!=lab.sha(sp):
                raise ValueError("Recovery provenance mismatch")
            if report["complete"]:
                print(json.dumps(report,indent=2));return
            suite=lab.read(sp)
        else:
            if sp.exists():raise ValueError("Incomplete recovery setup; preserve and rename the recovery directory before retrying")
            seed=random.SystemRandom().randrange(2**31-1000)
            suite=eval_suite(seed,96,all_prompts(folder))
            lab.atomic(sp,suite)
            report={"protocol":PROTOCOL,"recovered_from":original["protocol"],"original_report_sha256":source_hash,
                    "suite_sha256":lab.sha(sp),"holdout_seed":seed,"engine_sha256":engine,"complete":False,
                    "warning":"Exploratory recovery with expanded generator; not the originally preregistered final benchmark.",
                    "arms":original["arms"],"results":{}}
        lab.atomic(rp,report)
        deadline=time.monotonic()+args.eval_minutes*60
        results={}
        try:
            for name,adapter in adapters.items():
                print("Evaluating",name,flush=True)
                results[name]=civ.evaluate(model,adapter,suite,out,name,original["seed"],deadline)
                report["results"][name]={"scores":results[name]["scores"],"strict":results[name]["strict"]}
                lab.atomic(rp,report)
            report["comparison"]=compare(results);report["complete"]=True;report.pop("error",None)
            lab.atomic(rp,report);print(json.dumps(report,indent=2))
        except BaseException as e:
            report["error"]=str(e);lab.atomic(rp,report);raise

def snapshot():
    paths=sorted(root().glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:5]
    # Keep polling payloads small: summaries, not checkpoint manifests or training examples.
    reports=[]
    for path in paths:
        r=lab.read(path)
        reports.append({k:v for k,v in r.items() if k not in ("initial","base_receipt","engine_sha256")})
        for a in reports[-1].get("arms",{}).values():
            student=a.pop("student",None);a["student_id"]=student["id"] if student else "base"
    return {"reports":reports}

def add_args(p):
    p.add_argument("--arm-minutes",type=int,default=30)
    p.add_argument("--eval-minutes",type=int,default=15)
    p.add_argument("--steps",type=int,default=24)
    p.add_argument("--seed",type=int)
    p.add_argument("--inherit-v4",action="store_true")

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    r=sub.add_parser("run");add_args(r);sub.add_parser("status")
    q=sub.add_parser("recover");q.add_argument("--trial",required=True);q.add_argument("--eval-minutes",type=int,default=15)
    a=p.parse_args()
    if a.command=="run":run(a)
    elif a.command=="recover":recover(a)
    else:print(json.dumps(snapshot()))
if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
