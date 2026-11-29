"""Three bounded learning loops; separate version registry, shared base and global worker lock."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import platform
import random
import secrets
import signal
import sys
import time
import uuid
import fast_research as lab
from fast_data import cases,write_jsonl,score
from learning_data import (fetch_source,validate_pack,task_pool,select_training,select_method,
                           fact_tasks,fact_recall,make_training,eval_suite,METHODS,digest,select_knowledge,validate_eval)

def root(): return lab.ROOT/"grounded_v4"
STATE_KEYS={"champion.json":"champion","initial_parent.json":"initial_parent","methods.json":"methods","replay.json":"replay"}
def load_state():
    state=lab.read(root()/"state.json")
    if state is not None: return state
    # Read old V4 files without modifying or deleting them.
    return {"champion":lab.read(root()/"champion.json"),"initial_parent":lab.read(root()/"initial_parent.json"),
            "methods":lab.read(root()/"methods.json",[]),"replay":lab.read(root()/"replay.json",[]),"committed":{}}
def record(path,default=None):
    if path in STATE_KEYS: return load_state().get(STATE_KEYS[path],default)
    return lab.read(root()/path,default)
def save(path,obj): lab.atomic(root()/path,obj)
def commit_state(state): save("state.json",state)


def knowledge_import():
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+45
        root().mkdir(parents=True,exist_ok=True)
        tmp=root()/("import-"+uuid.uuid4().hex[:8]+".json")
        lab.child([sys.executable,str(Path(__file__).resolve()),"_fetch","--output",str(tmp)],
                  root()/"knowledge-download.log",deadline,offline=False)
        pack=lab.read(tmp); validate_pack(pack)
        dest=root()/"knowledge"/(pack["facts_sha256"]+".json")
        if not dest.exists(): lab.atomic(dest,pack)
        save("knowledge-current.json",{"path":str(dest),"sha256":lab.sha(dest)})
        tmp.unlink(missing_ok=True)
        print(json.dumps({"records":len(pack["facts"]),"source":pack["source"],"snapshot":str(dest)}))

def get_pack():
    ref=record("knowledge-current.json")
    if not ref:return None,[]
    path=Path(ref["path"])
    if lab.sha(path)!=ref["sha256"]:raise RuntimeError("Knowledge snapshot changed")
    pack=lab.read(path); return ref,validate_pack(pack)

def worker(mode,model,adapter,payload,folder,name,seed,deadline,samples=2):
    inp=folder/(name+".input.json");out=folder/(name+".json")
    lab.atomic(inp,payload)
    cmd=[sys.executable,str(Path(__file__).with_name("learning_worker.py")),mode,"--model",str(model),"--input",str(inp),
         "--output",str(out),"--seed",str(seed),"--samples",str(samples)]
    if adapter:cmd+=["--adapter",str(adapter)]
    lab.child(cmd,folder/(name+".log"),deadline)
    return lab.read(out)

def train(model,parent,folder,rows,seed,steps,deadline):
    data=folder/"data"; data.mkdir(parents=True)
    valid=cases(seed+1,24)
    for filename,items in (("train",rows),("valid",valid)):
        write_jsonl(data/(filename+".jsonl"),({"messages":[{"role":"user","content":r["prompt"]},{"role":"assistant","content":r["answer"]}]} for r in items))
    adapter=folder/"adapter"; adapter.mkdir()
    cmd=[sys.executable,"-m","mlx_lm","lora","--model",str(model),"--train","--data",str(data),
         "--adapter-path",str(adapter),"--iters",str(steps),"--batch-size","1","--max-seq-length","192",
         "--learning-rate","1e-5","--num-layers","8","--seed",str(seed%2147483647),"--mask-prompt",
         "--steps-per-eval",str(steps),"--val-batches","4","--steps-per-report","4","--save-every",str(steps)]
    if parent:cmd+=["--resume-adapter-file",str(parent/"adapters.safetensors")]
    lab.atomic(folder/"recipe.json",{"seed":seed,"steps":steps,"command":cmd,"data":lab.manifest(data)})
    start=time.monotonic();lab.child(cmd,folder/"train.log",deadline)
    if not (adapter/"adapters.safetensors").is_file() or not (adapter/"adapter_config.json").is_file():raise RuntimeError("Missing trained adapter")
    meta={"elapsed_seconds":time.monotonic()-start,"files":lab.manifest(adapter)}
    lab.atomic(folder/"training.json",meta);return adapter,meta

def evaluate_three(model,parent,control,candidate,suite,folder,prefix,seed,deadline):
    results={}
    for name,adapter in (("parent",parent),("control",control),("candidate",candidate)):
        if name=="candidate" and candidate==control:
            result=results["control"]
            lab.atomic(folder/(prefix+"_candidate.json"),result)
        else:
            result=worker("evaluate",model,adapter,suite,folder,prefix+"_"+name,seed,deadline)
        validate_eval(result["rows"],suite)
        # The supervisor recomputes aggregate metrics instead of trusting a worker's summary.
        results[name]={**result,"scores":score(result["rows"]),
                       "strict":sum(r["strict"] for r in result["rows"])/len(suite)}
    return results

def comparison(results):
    decision=lab.gate(results["candidate"],results["parent"],results["control"])
    return {"scores":{k:v["scores"] for k,v in results.items()},"strict":{k:v["strict"] for k,v in results.items()},"decision":decision}

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 1<=args.rounds<=5 or not 8<=args.steps<=100 or not 5<=args.minutes<=180:raise ValueError("Invalid budget")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        root().mkdir(parents=True,exist_ok=True);deadline=time.monotonic()+args.minutes*60
        session=uuid.uuid4().hex[:12]
        lab.status(state="running",stage="V4 starting",session=session,round=0,rounds=args.rounds,minutes=args.minutes,started=time.time(),worker_log=None,error=None)
        try:
            model=lab.setup(deadline)
            ref,facts=get_pack()
            if args.require_knowledge and not facts:raise RuntimeError("Import source knowledge first")
            state=load_state()
            registry=state["champion"] or state["initial_parent"]
            if registry is None and args.inherit_v2:
                registry=lab.read(lab.ROOT/"champion.json")
                if not registry:raise RuntimeError("No V2 champion to inherit")
                lab.verify_version(registry)
                state={**state,"initial_parent":registry};commit_state(state)

            history=list(state["methods"])
            replay_bank=list(state["replay"])
            for i in range(args.rounds):
                lab.check(deadline);rid="v4-"+session+"-"+str(i+1)
                folder=root()/"runs"/rid;folder.mkdir(parents=True)
                seed=secrets.randbelow(2**31-1000)+1
                parent=lab.verify_version(registry);method=select_method(history,i)
                lab.status(stage="V4 verified exploration",round=i+1,run=rid)
                previous=registry.get("scores",{}).get("all",0) if registry else 0
                level=3 if previous<.65 else 5
                pool=task_pool(seed,36,level)
                probes=worker("probe",model,parent,pool,folder,"probe",seed,deadline)
                chosen=select_training(pool,probes,method,seed,24)
                control_rows=select_training(pool,probes,"balanced",seed,24)
                knowledge=[]
                if facts:
                    lab.status(stage="V4 probing external knowledge")
                    fact_pool=fact_tasks(facts,seed,18)
                    fact_probes=worker("probe",model,parent,fact_pool,folder,"knowledge_probe",seed,deadline,samples=1)
                    knowledge=select_knowledge(fact_pool,fact_probes,12)
                rng=random.Random(seed+3)
                prior=rng.sample(replay_bank,min(6,len(replay_bank)))
                replay=prior+cases(seed+3,12-len(prior))
                a=make_training(chosen,seed,knowledge,replay)
                b=make_training(control_rows,seed,knowledge,replay)
                lab.atomic(folder/"experiment.json",{"run":rid,"parent":registry["id"] if registry else None,"method":method,
                    "policy":"measured bandit; deterministic solver labels","seed":seed,"knowledge":ref,"selected":chosen,
                    "control":control_rows,"replay":replay,"knowledge_training":knowledge,
                    "solver_labels_used":True,"difficulty_limit":level,"probe_successes":sum(x["correct_count"] for x in probes),
                    "steps":args.steps,"engine_sha256":lab.sha(Path(__file__))})
                lab.status(stage="V4 matched-step control")
                cdir=folder/"control";cdir.mkdir();control,cm=train(model,parent,cdir,b,seed,args.steps,deadline)
                lab.status(stage="V4 adaptive learner")
                identical=a==b
                if identical:
                    candidate,nm=control,cm
                else:
                    ndir=folder/"candidate";ndir.mkdir();candidate,nm=train(model,parent,ndir,a,seed,args.steps,deadline)
                lab.status(stage="V4 transfer screening")
                excluded={r["prompt"] for r in a+b}
                suite=eval_suite(secrets.randbits(31),48,excluded)
                screen=evaluate_three(model,parent,control,candidate,suite,folder,"screen",seed,deadline)
                report={"run":rid,"parent":registry["id"] if registry else None,"method":method,"recipe":method,
                        **comparison(screen),"promoted":False,"knowledge_records":len(knowledge),
                        "training_seconds":{"control":cm["elapsed_seconds"],"candidate":nm["elapsed_seconds"]},
                        "probe_attempts":sum(x["samples"] for x in probes),"knowledge_recall":None,
                        "identical_training":identical,"finalized":False,"transactional":True,
                        "warning":"Matched steps, not equal total compute; procedural transfer only."}
                lab.atomic(folder/"report.json",report)
                if knowledge:
                    lab.status(stage="V4 source recall measurement")
                    kr=evaluate_three(model,parent,control,candidate,fact_recall(knowledge),folder,"knowledge",seed,deadline)
                    report["knowledge_recall"]={k:v["scores"]["all"] for k,v in kr.items()}
                    lab.atomic(folder/"report.json",report)
                report["knowledge_gate_passed"]=not knowledge or report["knowledge_recall"]["candidate"]>=report["knowledge_recall"]["parent"]-1/12
                promoted=False
                if not identical and report["decision"]["screen_passed"] and report["knowledge_gate_passed"]:
                    lab.status(stage="V4 fresh confirmation")
                    confirm=evaluate_three(model,parent,control,candidate,eval_suite(secrets.randbits(31),72,excluded|{r["prompt"] for r in suite}),folder,"confirm",seed,deadline)
                    report["confirmation"]=comparison(confirm)
                    if report["confirmation"]["decision"]["screen_passed"]:
                        registry={"id":rid,"parent":report["parent"],"adapter":str(candidate),"files":lab.manifest(candidate),
                                  "scores":confirm["candidate"]["scores"],"evidence":str(folder/"report.json")}
                        promoted=True
                        lab.atomic(folder/"version.json",registry)
                        unique={digest({"prompt":x["prompt"],"answer":x["answer"]}):x for x in replay_bank+chosen+knowledge}
                        replay_bank=list(unique.values())[-240:]

                # Reward is measured exploratory screening difference; not proof of improvement.
                # Reward reflects transfer per relative training cost, not synthetic training accuracy.
                reward=report["decision"]["vs_control"]["delta"]-0.02*max(0,nm["elapsed_seconds"]/max(cm["elapsed_seconds"],.001)-1)
                report["method_reward"]=reward
                history.append({"run":rid,"method":method,"reward":reward,"promoted":promoted,"identical_training":identical})
                report["promotion_eligible"]=promoted
                lab.atomic(folder/"report.json",report)
                # One atomic state replacement is the commit point for the champion, policy and replay.
                state={**state,"champion":registry if promoted else state["champion"],"methods":history,"replay":replay_bank,
                       "committed":{**state["committed"],rid:promoted}}
                commit_state(state)
                report.update(promoted=promoted,finalized=True)
                lab.atomic(folder/"report.json",report)
                lab.event("grounded_result",**report)
                lab.status(stage="V4 round complete",last_result=report)
            lab.status(state="completed",stage="idle",worker_log=None)
        except TimeoutError as e:
            lab.status(state="timeout",stage="idle",worker_log=None,error=str(e))
        except (InterruptedError,KeyboardInterrupt) as e:
            lab.status(state="stopped",stage="idle",worker_log=None,error=str(e))
        except Exception as e:
            lab.status(state="failed",stage="idle",worker_log=None,error=str(e));raise

def snapshot():
    state=load_state()
    reports=[lab.read(p) for p in sorted((root()/"runs").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:20]]
    for report in reports:
        if report.get("transactional"):
            report["finalized"]=report["run"] in state["committed"]
            report["promoted"]=state["committed"].get(report["run"],False)
    return {"champion":record("champion.json"),"initial_parent":record("initial_parent.json"),
            "methods":record("methods.json",[]),"reports":reports,"knowledge":record("knowledge-current.json"),
            "root":str(root()),"replay_records":len(record("replay.json",[]))}

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    r=sub.add_parser("run");r.add_argument("--minutes",type=int,default=90);r.add_argument("--rounds",type=int,default=2);r.add_argument("--steps",type=int,default=24)
    r.add_argument("--require-knowledge",action="store_true");r.add_argument("--inherit-v2",action="store_true")
    sub.add_parser("import-worldbank");sub.add_parser("status")
    f=sub.add_parser("_fetch");f.add_argument("--output",required=True)
    a=p.parse_args()
    if a.command=="_fetch":lab.atomic(Path(a.output),fetch_source())
    elif a.command=="import-worldbank":knowledge_import()
    elif a.command=="status":print(json.dumps(snapshot()))
    else:run(a)
if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
