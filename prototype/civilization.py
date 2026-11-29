"""Bounded specialist evolution and verified peer teaching, separate from V2/V4."""
import argparse
from pathlib import Path
import platform
import random
import secrets
import signal
import sys
import time
import uuid
import json
import fast_research as lab
from fast_data import cases,score,normalize
from grounded_audit import format_tolerant
from learning_data import task_pool,eval_suite,validate_eval,make_training
from three_loop import train,worker,comparison,evaluate_three,record
from evolution_policy import DEFAULT,propose,curriculum,fitness

ROLES={"reasoner":("calculation","state","planning"),
       "linguist":("ordering","strings","rules")}
WARNING="Exploratory procedural results. Peer curriculum selection uses solver-verified final answers, not verified reasoning traces. Extra specialist compute is measured, not matched."

def root():return lab.ROOT/"civilization_v6"
def load_state():
    return lab.read(root()/"state.json",{"agents":{},"student":None,"initial_parent":None,"initialized":False,"epochs":{},"replay":[]})
def commit(state):lab.atomic(root()/"state.json",state)

def pool(seed,families,count,exclude=(),level=3):
    rng=random.Random(seed);seen=set(exclude);groups={f:[] for f in families}
    if count%len(families):raise ValueError("Unbalanced requested pool")
    per=count//len(families)
    for _ in range(100):
        for r in task_pool(rng.randrange(2**31),36,level):
            g=groups.get(r["family"])
            if g is not None and len(g)<per and r["prompt"] not in seen:
                g.append(r);seen.add(r["prompt"])
        if all(len(g)==per for g in groups.values()):
            return [groups[f][i] for i in range(per) for f in families]
    raise RuntimeError("Unable to generate fresh balanced tasks")

def verified(suite,result):
    rows=result["rows"]
    validate_eval(rows,suite)
    if any(not isinstance(x.get("output"),str) for x in rows):raise ValueError("Missing raw answers")
    rows=[{**r,"correct":format_tolerant(r["output"],r["answer"]),
           "strict":normalize(r["output"])==normalize(r["answer"])} for r in rows]
    return {"rows":rows,"scores":score(rows),"strict":sum(r["strict"] for r in rows)/len(rows)}

def evaluate(model,adapter,suite,folder,name,seed,deadline):
    return verified(suite,worker("evaluate",model,adapter,suite,folder,name,seed,deadline))

def specialist_gate(new,old):
    pair=lab.paired(new,old)
    family={f:new["scores"][f]-old["scores"][f] for f in new["scores"] if f!="all"}
    passed=pair["delta"]>=.05 and pair["p_one_sided"]<=.05 and min(family.values())>=-.125
    return {"passed":passed,"paired":pair,"family_deltas":family}

def teacher_examples(tasks,student,teachers,seed,limit=12):
    """Match distinct peer-selected and random solver examples on family and difficulty.
    Both arms draw from the same student failures. Teacher correctness is recomputed
    from raw answers; no invented rationale or model-provided score is trusted.
    """
    s={r["id"]:r for r in student["rows"]}
    t={name:{r["id"]:{**r,"correct":format_tolerant(r["output"],r["answer"])} for r in result["rows"]} for name,result in teachers.items()}
    rng=random.Random(seed);rows=list(tasks);rng.shuffle(rows)
    failures=[r for r in rows if not s[r["id"]]["correct"]]
    solved={}
    for r in failures:
        names=[name for name in sorted(t) if r["family"] in ROLES[name] and r["id"] in t[name] and t[name][r["id"]]["correct"]]
        if names:solved[r["id"]]=names[0]
    groups={}
    for r in failures:groups.setdefault((r["family"],r["difficulty"]),[]).append(r)
    pairs=[]
    for group in groups.values():
        eligible=[r for r in group if r["id"] in solved]
        n=min(len(eligible),len(group)//2)
        selected=eligible[:n]
        selected_ids={r["id"] for r in selected}
        controls=[r for r in group if r["id"] not in selected_ids]
        rng.shuffle(controls)
        for r,other in zip(selected,controls):
            name=solved[r["id"]]
            pairs.append({"teacher":name,"selected":r,"control":other,"verified_output":t[name][r["id"]]["output"],
                          "control_also_teacher_solved":other["id"] in solved})
    rng.shuffle(pairs)
    pairs=pairs[:limit]
    return pairs

def checkpoint(identifier,adapter,parent,scores,folder):
    return {"id":identifier,"adapter":str(adapter),"files":lab.manifest(adapter),
            "parent":parent["id"] if parent else None,"scores":scores,"evidence":str(folder/"report.json")}

def run_epoch(model,state,folder,seed,steps,deadline,commit_fn=None):
    if commit_fn is None:commit_fn=commit
    started=time.monotonic()
    rid=folder.name;state={**state,"agents":dict(state["agents"]),"epochs":dict(state["epochs"]),
        "research_history":{k:list(v) for k,v in state.get("research_history",{}).items()}}
    report={"epoch":rid,"complete":False,"specialists":{},"teaching":None,"warning":WARNING,"seed":seed,"steps":steps}
    def update():lab.atomic(folder/"report.json",report)
    update()
    excluded={r["prompt"] for r in state["replay"]}
    for rec in state["agents"].values():excluded.update(r["prompt"] for r in rec.get("replay",[]))
    for i,(name,families) in enumerate(ROLES.items()):
        lab.check(deadline)
        lab.status(stage="Civilization: training "+name)
        old=state["agents"].get(name) or state["initial_parent"]
        parent=lab.verify_version(old)
        af=folder/name;af.mkdir()
        incumbent=state["agents"].get(name,{})
        history=state["research_history"].setdefault(name,[])
        parent_genome=incumbent.get("genome",DEFAULT)
        genome,mutation=propose(parent_genome,history,seed+i)
        child_id=rid+"-"+name
        generation=int(incumbent.get("generation",0))+1
        lab.atomic(af/"hypothesis.json",{"child":child_id,"generation":generation,
            "parent":old["id"] if old else "base","parent_genome":parent_genome,
            "genome":genome,"mutation":mutation})
        candidates=pool(seed+10*i,families,36,excluded,genome["level"])
        excluded.update(r["prompt"] for r in candidates)
        # Frontier needs actual sampled attempts; all other policies can use greedy probes.
        if genome["strategy"]=="frontier":
            sampled=worker("probe",model,parent,candidates,af,"training_samples",seed,deadline,samples=2)
            expected={r["id"]:r for r in candidates}
            if len(sampled)!=len(expected) or {x["id"] for x in sampled}!=set(expected):
                raise ValueError("Incomplete specialist probe")
            outcomes={}
            for x in sampled:
                outputs=x["outputs"]
                if len(outputs)!=2 or not all(isinstance(y,str) for y in outputs):
                    raise ValueError("Invalid specialist samples")
                outcomes[x["id"]]=(sum(format_tolerant(y,expected[x["id"]]["answer"]) for y in outputs),2)
        else:
            probe=evaluate(model,parent,candidates,af,"training_probe",seed,deadline)
            outcomes={r["id"]:(int(r["correct"]),1) for r in probe["rows"]}
        rng=random.Random(seed+i)
        data=curriculum(candidates,outcomes,families,genome,seed+i)
        private_replay=incumbent.get("replay",[])
        prior=rng.sample(private_replay,min(genome["replay"],len(private_replay)))
        replay=prior+cases(seed+100+i,12-len(prior))
        excluded.update(r["prompt"] for r in replay)
        lab.atomic(af/"curriculum.json",{"selected":data,"replay":replay})
        adapter,meta=train(model,parent,af,make_training(data,seed,[],replay),seed,steps,deadline)
        suite=pool(seed+10*i+1,families,24,excluded)
        excluded.update(r["prompt"] for r in suite)
        before=evaluate(model,parent,suite,af,"parent",seed,deadline)
        after=evaluate(model,adapter,suite,af,"candidate",seed,deadline)
        gate=specialist_gate(after,before)
        agent_report={"previous":old["id"] if old else "base","candidate_scores":after["scores"],
                      "parent_scores":before["scores"],"gate":gate,"train_seconds":meta["elapsed_seconds"],"accepted":False,
                      "genome":genome,"mutation":mutation,"child":child_id,"generation":generation}
        if gate["passed"]:
            fresh=pool(seed+10*i+2,families,24,excluded);excluded.update(r["prompt"] for r in fresh)
            p=evaluate(model,parent,fresh,af,"confirm_parent",seed,deadline)
            c=evaluate(model,adapter,fresh,af,"confirm_candidate",seed,deadline)
            confirm=specialist_gate(c,p);agent_report["confirmation"]=confirm
            if confirm["passed"]:
                rec=checkpoint(child_id,adapter,old,c["scores"],folder)
                rec.update(genome=genome,generation=generation,mutation=mutation)
                saved={r["prompt"]:r for r in private_replay+data}
                rec["replay"]=list(saved.values())[-120:]
                state["agents"][name]=rec;agent_report["accepted"]=True
        reward=fitness(gate,agent_report.get("confirmation"))
        agent_report["fitness"]=reward
        history.append({"child":child_id,"parent":old["id"] if old else "base","genome":genome,
                        "reward":reward,"accepted":agent_report["accepted"],"generation":generation})
        report["specialists"][name]=agent_report;update()
    # Specialists cannot see public benchmark answers or the future student test suite.
    student=state["student"] or state["initial_parent"]
    student_adapter=lab.verify_version(student)
    lab.status(stage="Civilization: discovering teachable failures")
    all_families=tuple(f for fs in ROLES.values() for f in fs)
    teaching_pool=pool(seed+80,all_families,72,excluded)
    excluded.update(r["prompt"] for r in teaching_pool)
    student_before=evaluate(model,student_adapter,teaching_pool,folder,"student_probe",seed,deadline)
    teachers={}
    for name in ROLES:
        rec=state["agents"].get(name)
        if not rec:continue
        subset=[r for r in teaching_pool if r["family"] in ROLES[name]]
        teachers[name]=evaluate(model,lab.verify_version(rec),subset,folder,"teach_"+name,seed,deadline)
    pairs=teacher_examples(teaching_pool,student_before,teachers,seed)
    lab.atomic(folder/"lessons.json",pairs)
    teach={"pairs":len(pairs),"per_teacher":{n:sum(p["teacher"]==n for p in pairs) for n in ROLES},
           "accepted":False,"status":"insufficient matched lessons",
           "control_also_teacher_solved":sum(p["control_also_teacher_solved"] for p in pairs)}
    report["teaching"]=teach;update()
    if len(pairs)>=6:
        # Keep record counts, steps and initial student weights matched; specialist overhead is extra.
        prior=random.Random(seed+90).sample(state["replay"],min(6,len(state["replay"])))
        replay=prior+cases(seed+90,12-len(prior))
        a=make_training([p["selected"] for p in pairs],seed,[],replay)
        b=make_training([p["control"] for p in pairs],seed,[],replay)
        for r in replay:excluded.add(r["prompt"])
        lab.status(stage="Civilization: training student control")
        cf=folder/"student_control";cf.mkdir();control,cm=train(model,student_adapter,cf,b,seed,steps,deadline)
        lab.status(stage="Civilization: learning verified peer lessons")
        nf=folder/"student_candidate";nf.mkdir();candidate,nm=train(model,student_adapter,nf,a,seed,steps,deadline)
        lab.status(stage="Civilization: independent transfer screening")
        suite=eval_suite(seed+91,48,excluded)
        screen=evaluate_three(model,student_adapter,control,candidate,suite,folder,"screen",seed,deadline)
        screen={k:verified(suite,v) for k,v in screen.items()}
        teach.update(status="screened",screen=comparison(screen),train_seconds={"candidate":nm["elapsed_seconds"],"control":cm["elapsed_seconds"]})
        if teach["screen"]["decision"]["screen_passed"]:
            fresh=eval_suite(seed+92,72,excluded|{r["prompt"] for r in suite})
            confirm=evaluate_three(model,student_adapter,control,candidate,fresh,folder,"confirm",seed,deadline)
            confirm={k:verified(fresh,v) for k,v in confirm.items()}
            teach["confirmation"]=comparison(confirm)
            if teach["confirmation"]["decision"]["screen_passed"]:
                state["student"]=checkpoint(rid+"-student",candidate,student,confirm["candidate"]["scores"],folder)
                teach["accepted"]=True;teach["status"]="accepted"
                saved={r["prompt"]:r for r in state["replay"]+[p["selected"] for p in pairs]}
                state["replay"]=list(saved.values())[-120:]
        update()
    report["elapsed_seconds"]=time.monotonic()-started
    # Registry commit is the single authoritative point for private and shared updates.
    state["epochs"][rid]={"agents":{n:r["accepted"] for n,r in report["specialists"].items()},"student":teach["accepted"]}
    lab.check(deadline)
    update();commit_fn(state)
    report["complete"]=True;update()
    return state,report

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 1<=args.epochs<=3 or not 8<=args.steps<=100 or not 5<=args.minutes<=180:raise ValueError("Invalid civilization budget")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        lab.status(state="running",stage="Civilization starting",round=0,rounds=args.epochs,started=time.time(),minutes=args.minutes,error=None,worker_log=None)
        try:
            model=lab.setup(deadline);state=load_state()
            if not state["initialized"]:
                parent=record("champion.json") if args.inherit_v4 else None
                if args.inherit_v4 and not parent:raise RuntimeError("No V4 champion to inherit")
                lab.verify_version(parent);state.update(initialized=True,initial_parent=parent);commit(state)
            for i in range(args.epochs):
                lab.check(deadline)
                folder=root()/"epochs"/("civ-"+uuid.uuid4().hex[:12]);folder.mkdir(parents=True)
                lab.status(round=i+1,stage="Civilization epoch",run=folder.name)
                state,report=run_epoch(model,state,folder,secrets.randbelow(2**31-1000),args.steps,deadline)
                lab.event("civilization_result",**report)
            lab.status(state="completed",stage="idle",worker_log=None)
        except (InterruptedError,KeyboardInterrupt):
            lab.status(state="stopped",stage="idle",worker_log=None)
        except TimeoutError as e:
            lab.status(state="timeout",stage="idle",worker_log=None,error=str(e))
        except Exception as e:
            lab.status(state="failed",stage="idle",worker_log=None,error=str(e));raise

def snapshot():
    state=load_state()
    reports=[]
    for p in sorted((root()/"epochs").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:10]:
        r=lab.read(p);committed=state["epochs"].get(r["epoch"]);r["complete"]=committed is not None
        if not committed:
            for s in r["specialists"].values():s["accepted"]=False
            if r["teaching"]:r["teaching"]["accepted"]=False
        reports.append(r)
    return {"agents":state["agents"],"student":state["student"],"initial_parent":state["initial_parent"],
            "initialized":state["initialized"],"reports":reports,"root":str(root()),
            "research_history":{name:{"trials":len(h),"accepted":sum(x["accepted"] for x in h)} for name,h in state.get("research_history",{}).items()}}

def add_run_args(p):
    p.add_argument("--epochs",type=int,default=1)
    p.add_argument("--steps",type=int,default=24)
    p.add_argument("--minutes",type=int,default=90)
    p.add_argument("--inherit-v4",action="store_true")
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    r=sub.add_parser("run");add_run_args(r);sub.add_parser("status")
    a=p.parse_args()
    if a.command=="run":run(a)
    else:print(json.dumps(snapshot()))
if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
