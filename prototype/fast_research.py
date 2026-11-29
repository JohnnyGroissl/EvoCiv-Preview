"""Bounded local research alpha. Fixed recipes; no agent-controlled tools, code, or evaluator."""
import argparse
import collections
import contextlib
import fcntl
import hashlib
import json
import math
import os
import platform
from pathlib import Path
import random
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from fast_data import cases, training

ROOT=Path(os.environ.get("EVOCIV_STATE",Path(__file__).parent/"state")).expanduser().resolve()/"fast_v2"
MODEL="mlx-community/Qwen2.5-0.5B-Instruct-4bit"
AGENTS={"scientist":"Prioritize reasoning transfer.","engineer":"Prioritize reproducible low-cost training.",
        "teacher":"Prioritize the weakest task families.","critic":"Prioritize avoiding catastrophic forgetting."}
RECIPES=("reasoning","language","transfer")
WORKER=Path(__file__).with_name("fast_worker.py")
LOCK_HANDLE=None

def atomic(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as f:
        json.dump(obj,f,indent=2); f.flush(); os.fsync(f.fileno()); name=f.name
    os.replace(name,path)

def read(path,default=None):
    return json.loads(path.read_text()) if path.exists() else default

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def manifest(folder):
    return {str(p.relative_to(folder)):sha(p) for p in sorted(folder.rglob("*")) if p.is_file() and ".cache" not in p.parts}

def event(kind,**data):
    rec={"time":time.time(),"kind":kind,**data}
    with (ROOT/"events.jsonl").open("a") as f:
        f.write(json.dumps(rec)+"\n"); f.flush(); os.fsync(f.fileno())

def status(**data):
    old=read(ROOT/"status.json",{})
    atomic(ROOT/"status.json",{**old,**data,"updated":time.time()})

def check(deadline):
    if (ROOT/"stop").exists(): raise InterruptedError("Stop requested")
    if time.monotonic()>=deadline: raise TimeoutError("Session time budget exhausted")
    if shutil.disk_usage(ROOT).free<2*1024**3: raise RuntimeError("Less than 2 GiB disk free")
    try:
        import psutil
        if psutil.virtual_memory().available<1024**3: raise RuntimeError("Less than 1 GiB available memory")
    except ImportError: pass

def terminate(proc):
    if proc.poll() is not None: return
    with contextlib.suppress(ProcessLookupError): os.killpg(proc.pid,signal.SIGTERM)
    try: proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError): os.killpg(proc.pid,signal.SIGKILL)
        proc.wait()

class WorkerError(RuntimeError):
    pass


def child(cmd, log, deadline, offline=True):
    check(deadline)
    env={**os.environ,"HF_HUB_OFFLINE":"1" if offline else "0","HF_HUB_DISABLE_TELEMETRY":"1","TOKENIZERS_PARALLELISM":"false"}
    status(worker_log=str(log),worker_started=time.time())
    with log.open("w") as f:
        f.write(json.dumps(cmd)+"\n"); f.flush()
        proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,start_new_session=True,
                              pass_fds=(LOCK_HANDLE.fileno(),) if LOCK_HANDLE is not None else ())
        try:
            while proc.poll() is None:
                check(deadline); time.sleep(0.5)
            if proc.returncode: raise WorkerError(f"Worker exited {proc.returncode}; see {log}")
        finally: terminate(proc)

@contextlib.contextmanager
def exclusive():
    global LOCK_HANDLE
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/"session.lock").open("a") as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError("A fast research operation is already active")
        previous=LOCK_HANDLE; LOCK_HANDLE=f
        try: yield
        finally:
            LOCK_HANDLE=previous
            fcntl.flock(f,fcntl.LOCK_UN)

def setup(deadline):
    folder=ROOT/"base"
    receipt=ROOT/"base.json"
    r=read(receipt)
    if r:
        if manifest(folder)!=r["files"]: raise RuntimeError("Base model integrity mismatch; restore or move fast_v2/base and base.json")
        return folder
    status(stage="downloading model")
    script="""import json,sys
from huggingface_hub import HfApi,snapshot_download
repo,folder,receipt=sys.argv[1:]
revision=HfApi().model_info(repo,token=False).sha
snapshot_download(repo,revision=revision,local_dir=folder,token=False,allow_patterns=['*.json','*.safetensors','*.txt','*.jinja','*.model'])
open(receipt,'w').write(json.dumps({'repo':repo,'revision':revision}))
"""
    tmp=ROOT/"download.json"
    child([sys.executable,"-c",script,MODEL,str(folder),str(tmp)],ROOT/"download.log",deadline,offline=False)
    if not (folder/"config.json").is_file() or not list(folder.glob("*.safetensors")): raise RuntimeError("Missing model files")
    atomic(receipt,{**read(tmp),"files":manifest(folder)})
    return folder

def worker(mode,model,adapter,payload,folder,name,deadline):
    inp=folder/(name+".input.json"); out=folder/(name+".json")
    atomic(inp,payload)
    cmd=[sys.executable,str(WORKER),mode,"--model",str(model),"--input",str(inp),"--output",str(out)]
    if adapter: cmd+=["--adapter",str(adapter)]
    child(cmd,folder/(name+".log"),deadline)
    return read(out)

def train(model,parent,folder,recipe,seed,steps,deadline):
    data=folder/"data"; training(data,seed,recipe)
    adapter=folder/"adapter"; adapter.mkdir()
    cmd=[sys.executable,"-m","mlx_lm","lora","--model",str(model),"--train","--data",str(data),
         "--adapter-path",str(adapter),"--iters",str(steps),"--batch-size","1","--max-seq-length","192",
         "--learning-rate","1e-5","--num-layers","8","--seed",str(seed%2147483647),"--mask-prompt",
         "--steps-per-eval",str(steps),"--val-batches","4","--steps-per-report","4","--save-every",str(steps)]
    if parent: cmd+=["--resume-adapter-file",str(parent/"adapters.safetensors")]
    atomic(folder/"recipe.json",{"recipe":recipe,"seed":seed,"steps":steps,"command":cmd,"data":manifest(data)})
    start=time.monotonic()
    child(cmd,folder/"train.log",deadline)
    if not (adapter/"adapters.safetensors").is_file() or not (adapter/"adapter_config.json").is_file():
        raise RuntimeError("Missing trained adapter or config")
    atomic(folder/"training.json",{"elapsed_seconds":time.monotonic()-start,"files":manifest(adapter)})
    return adapter

def paired(candidate,reference):
    a,b=candidate["rows"],reference["rows"]
    if not a or len(a)!=len(b): raise ValueError("Mismatched eval rows")
    if any((x["family"],x["prompt"],x["answer"])!=(y["family"],y["prompt"],y["answer"]) for x,y in zip(a,b)): raise ValueError("Evaluation cases differ")
    wins=sum(x["correct"] and not y["correct"] for x,y in zip(a,b))
    losses=sum(y["correct"] and not x["correct"] for x,y in zip(a,b))
    n=wins+losses
    p=sum(math.comb(n,k) for k in range(wins,n+1))/2**n if n else 1.0
    return {"wins":wins,"losses":losses,"delta":(wins-losses)/len(a),"p_one_sided":p}

def gate(candidate,parent,control):
    p,c=paired(candidate,parent),paired(candidate,control)
    regressions={f:candidate["scores"][f]-max(parent["scores"][f],control["scores"][f]) for f in candidate["scores"] if f!="all"}
    # Screening only; repeated tests require independent confirmation for broader claims.
    accepted=p["delta"]>=.05 and c["delta"]>=.05 and p["p_one_sided"]<=.05 and c["p_one_sided"]<=.05 and min(regressions.values())>=-.125
    return {"screen_passed":accepted,"vs_parent":p,"vs_control":c,"domain_deltas":regressions}

def choose(votes,index):
    valid=[v["output"].strip().lower().rstrip(".") for v in votes]
    count=collections.Counter(v for v in valid if v in RECIPES)
    if not count: return RECIPES[index%len(RECIPES)]
    return max(RECIPES,key=lambda r:(count[r],-((RECIPES.index(r)-index)%len(RECIPES))))

def verify_version(rec):
    if rec and (not (Path(rec["adapter"])/"adapters.safetensors").is_file() or manifest(Path(rec["adapter"]))!=rec["files"]): raise RuntimeError("Parent adapter integrity mismatch")
    return Path(rec["adapter"]) if rec else None

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64": raise RuntimeError("MLX execution requires Apple Silicon macOS")
    if not 1<=args.rounds<=5 or not 8<=args.steps<=100 or not 5<=args.minutes<=180: raise ValueError("Invalid research budget")
    with exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        session=uuid.uuid4().hex[:12]
        status(state="running",stage="starting",session=session,round=0,rounds=args.rounds,minutes=args.minutes,started=time.time(),worker_log=None,error=None)
        event("session_start",session=session,steps=args.steps,rounds=args.rounds,minutes=args.minutes)
        try:
            model=setup(deadline)
            registry=read(ROOT/"champion.json")
            agents=read(ROOT/"agents.json",{a:{"role":role,"votes":[]} for a,role in AGENTS.items()})
            for index in range(args.rounds):
                check(deadline)
                rid=f"{session}-{index+1}"; folder=ROOT/"runs"/rid; folder.mkdir(parents=True)
                parent=verify_version(registry)
                status(stage="research proposals",round=index+1,run=rid)
                inputs=[{"agent":a,"prompt":f"{role} Last screening result: {registry['scores'] if registry else 'none'}. Choose a curriculum."} for a,role in AGENTS.items()]
                votes=worker("advise",model,parent,inputs,folder,"advice",deadline)
                recipe=choose(votes,index)
                for v in votes:
                    agents[v["agent"]]["votes"].append({"run":rid,"output":v["output"],"selected":recipe})
                atomic(ROOT/"agents.json",agents)
                seed=random.SystemRandom().randrange(1,2**31-2)
                atomic(folder/"experiment.json",{"id":rid,"parent":registry["id"] if registry else None,"recipe":recipe,"training_seed":seed,"steps":args.steps,"base":read(ROOT/"base.json"),"engine_sha256":sha(Path(__file__))})
                status(stage="training matched-step control")
                control_dir=folder/"control"; control_dir.mkdir()
                control=train(model,parent,control_dir,"mixed",seed,args.steps,deadline)
                status(stage="training candidate")
                candidate_dir=folder/"candidate"; candidate_dir.mkdir()
                candidate=train(model,parent,candidate_dir,recipe,seed,args.steps,deadline)
                status(stage="independent screening")
                suite=cases(secrets.randbits(64),48,evaluation=True)
                pe=worker("evaluate",model,parent,suite,folder,"parent_eval",deadline)
                ce=worker("evaluate",model,control,suite,folder,"control_eval",deadline)
                ne=worker("evaluate",model,candidate,suite,folder,"candidate_eval",deadline)
                decision=gate(ne,pe,ce)
                report={"run":rid,"parent":registry["id"] if registry else None,"recipe":recipe,"scores":{"parent":pe["scores"],"control":ce["scores"],"candidate":ne["scores"]},"decision":decision}
                atomic(folder/"report.json",report)
                if decision["screen_passed"]:
                    # Confirm on a second fresh, separately generated suite before promotion.
                    status(stage="confirming candidate")
                    fresh=cases(secrets.randbits(64),72,evaluation=True)
                    pp=worker("evaluate",model,parent,fresh,folder,"parent_confirm",deadline)
                    cc=worker("evaluate",model,control,fresh,folder,"control_confirm",deadline)
                    nn=worker("evaluate",model,candidate,fresh,folder,"candidate_confirm",deadline)
                    confirmation=gate(nn,pp,cc); report["confirmation"]=confirmation
                    if confirmation["screen_passed"]:
                        registry={"id":rid,"parent":report["parent"],"adapter":str(candidate),"files":manifest(candidate),"scores":nn["scores"],"evidence":str(folder/"report.json")}
                        report["promoted"]=True
                        atomic(folder/"report.json",report)
                        atomic(folder/"version.json",registry)
                        atomic(ROOT/"champion.json",registry)
                report["promoted"]=bool(registry and registry["id"]==rid)
                atomic(folder/"report.json",report)
                event("research_result",**report)
                # Deterministic, evidence-only newsroom; never invent a breakthrough.
                status(stage="round complete",last_result=report,champion=registry)
            status(state="completed",stage="idle",worker_log=None)
            event("session_completed",session=session)
        except (InterruptedError,KeyboardInterrupt) as e:
            status(state="stopped",stage="idle",worker_log=None,error=str(e)); event("session_stopped",session=session)
        except Exception as e:
            status(state="failed",stage="idle",worker_log=None,error=str(e)); event("session_failed",session=session,error=str(e)); raise

def snapshot():
    state=read(ROOT/"status.json",{"state":"idle","stage":"idle"})
    if state.get("state")=="running":
        try:
            with exclusive(): state={**state,"state":"interrupted","stage":"idle","error":"Previous worker exited unexpectedly; completed artifacts preserved."}
        except RuntimeError: pass
    if state.get("state")=="running" and state.get("worker_log"):
        path=Path(state["worker_log"])
        if path.is_file():
            with path.open("rb") as f:
                f.seek(max(0,path.stat().st_size-4096))
                state["log_tail"]="\n".join(f.read().decode(errors="replace").splitlines()[-8:])
    state["disk_free_gib"]=round(shutil.disk_usage(ROOT).free/1024**3,2)
    try:
        import psutil
        state["memory_available_gib"]=round(psutil.virtual_memory().available/1024**3,2)
    except ImportError: pass
    if state.get("state")=="running" and state.get("started"):
        state["elapsed_seconds"]=max(0,round(time.time()-state["started"]))
    reports=[]
    for p in sorted((ROOT/"runs").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:20]:
        reports.append(read(p))
    result={"status":state,"champion":read(ROOT/"champion.json"),"agents":read(ROOT/"agents.json",{}),"reports":reports,"root":str(ROOT)}
    from three_loop import snapshot as grounded_snapshot
    result["grounded"]=grounded_snapshot()
    from public_benchmark import snapshot as benchmark_snapshot
    result["public_benchmark"]=benchmark_snapshot()
    from civilization import snapshot as civilization_snapshot
    result["civilization"]=civilization_snapshot()
    from compute_trial import snapshot as compute_trial_snapshot
    result["compute_trials"]=compute_trial_snapshot()
    return result

def model_action(args):
    with exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+300
        model=setup(deadline)
        if getattr(args,"civilization",False):
            from civilization import load_state
            rec=load_state()["student"]
            if not rec: raise RuntimeError("No promoted civilization student")
        elif getattr(args,"grounded",False):
            from three_loop import record
            rec=record("champion.json")
        else: rec=read(ROOT/"champion.json")
        if getattr(args,"grounded",False) and not rec: raise RuntimeError("No promoted V4 model")
        parent=verify_version(rec)
        folder=ROOT/"manual"/uuid.uuid4().hex[:12]; folder.mkdir(parents=True)
        if args.command=="chat":
            result=worker("chat",model,parent,{"prompt":args.prompt},folder,"chat",deadline)
            print(result["answer"])
        else:
            if not parent: raise RuntimeError("No promoted candidate to export")
            dst=folder/"model"
            child([sys.executable,"-m","mlx_lm","fuse","--model",str(model),"--adapter-path",str(parent),"--save-path",str(dst),"--dequantize"],folder/"export.log",deadline)
            worker("chat",dst,None,{"prompt":"Reply with the word ready."},folder,"reload_check",deadline)
            atomic(folder/"export.json",{"version":rec["id"],"files":manifest(dst),"warning":"Reload tested; standalone evaluation equivalence not established."})
            print(dst)

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    r=sub.add_parser("run"); r.add_argument("--minutes",type=int,default=90); r.add_argument("--rounds",type=int,default=2); r.add_argument("--steps",type=int,default=24)
    sub.add_parser("status"); sub.add_parser("stop"); export=sub.add_parser("export"); export.add_argument("--grounded",action="store_true"); export.add_argument("--civilization",action="store_true")
    chat=sub.add_parser("chat"); chat.add_argument("prompt"); chat.add_argument("--grounded",action="store_true"); chat.add_argument("--civilization",action="store_true")
    gr=sub.add_parser("grounded-run"); gr.add_argument("--minutes",type=int,default=90); gr.add_argument("--rounds",type=int,default=2); gr.add_argument("--steps",type=int,default=24)
    gr.add_argument("--require-knowledge",action="store_true"); gr.add_argument("--inherit-v2",action="store_true")
    sub.add_parser("import-worldbank")
    audit=sub.add_parser("audit"); audit.add_argument("--grounded",action="store_true"); audit.add_argument("--cases",type=int,choices=[24,48,72,96],default=48); audit.add_argument("--samples",type=int,default=2); audit.add_argument("--minutes",type=int,default=45); audit.add_argument("--seed",type=int)
    from public_benchmark import add_run_args
    bench=sub.add_parser("benchmark"); add_run_args(bench)
    prep=sub.add_parser("benchmark-prepare"); prep.add_argument("--minutes",type=int,default=5)
    from civilization import add_run_args as civilization_args
    civ=sub.add_parser("civilization-run"); civilization_args(civ)
    from compute_trial import add_args as trial_args
    trial=sub.add_parser("compute-trial"); trial_args(trial)
    args=p.parse_args()
    if getattr(args,"grounded",False) and getattr(args,"civilization",False):p.error("Select one lineage")
    ROOT.mkdir(parents=True,exist_ok=True)
    if args.command=="grounded-run":
        from three_loop import run as grounded_run
        grounded_run(args)
    elif args.command=="compute-trial":
        from compute_trial import run as compute_trial_run
        compute_trial_run(args)
    elif args.command=="civilization-run":
        from civilization import run as civilization_run
        civilization_run(args)
    elif args.command=="benchmark":
        from public_benchmark import run as benchmark_run
        benchmark_run(args)
    elif args.command=="benchmark-prepare":
        from public_benchmark import prepare as benchmark_prepare
        benchmark_prepare(args)
    elif args.command=="audit":
        from grounded_audit import run_audit
        run_audit(args)
    elif args.command=="import-worldbank":
        from three_loop import knowledge_import
        knowledge_import()
    elif args.command=="run": run(args)
    elif args.command=="status": print(json.dumps(snapshot()))
    elif args.command=="stop": (ROOT/"stop").touch(); print("Stop requested")
    else: model_action(args)

if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
