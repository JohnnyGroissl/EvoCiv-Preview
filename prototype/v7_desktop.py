"""Local desktop bridge. Only fixed research commands; no shell or remote execution."""
import argparse
import fcntl
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
import time
import tempfile
import fast_research as lab
import v8_civilization as v8

ROOT=lab.ROOT.parent/"v7_foundation"
HERE=Path(__file__).resolve().parent
COLLECTIONS={"runs":"Learning","school_trials":"School","repair_trials":"Repair",
             "public_audits":"Public benchmark","order_audits":"Ordering audit"}
FAMILIES=("math","ordering","strings","state","planning","rules")

def read(path,default=None):
    try:return json.loads(path.read_text())
    except (OSError,ValueError):return default

def locked(root):
    p=root/"session.lock"
    if not p.exists():return False
    try:
        with p.open("r") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return True
            fcntl.flock(f,fcntl.LOCK_UN)
    except OSError:return False
    return False

def tail(path,limit=14000):
    try:
        with path.open("rb") as f:
            f.seek(max(0,path.stat().st_size-limit));return f.read(limit).decode("utf-8","replace")
    except OSError:return ""

def metric(rows,label,values):
    if not isinstance(values,dict):return
    for domain,value in values.items():
        if isinstance(value,dict):value=value.get("accuracy")
        if isinstance(value,(float,int)) and not isinstance(value,bool) and 0<=value<=1:
            rows.append({"series":label,"domain":domain,"accuracy":value})

def collect_metrics(report):
    rows=[]
    if report.get("command")=="qualify":
        for name,r in report.get("models",{}).items():metric(rows,name,r.get("scores"))
    elif report.get("command")=="learn":
        for name,r in report.get("holdout",{}).items():metric(rows,name,r.get("scores"))
    elif report.get("protocol","").startswith("v7-school"):
        for phase,record in report.get("final",{}).items():
            for name,r in record.get("scores",{}).items():metric(rows,phase+" / "+name,r.get("scores"))
    elif report.get("protocol","").startswith("v7-continuation"):
        metric(rows,"founder",report.get("parent_screen",{}).get("scores"))
        for name,r in report.get("candidates",{}).items():metric(rows,name,r.get("screen",{}).get("scores"))
    elif report.get("protocol","").startswith("v7-order"):
        for name,r in report.get("models",{}).items():
            m=r.get("ordering",{});metric(rows,name,{"ordering":m.get("all",{}).get("accuracy")})
            if m.get("groups"):metric(rows,name,{"all presentations":m.get("all_three_correct",0)/m["groups"]})
    else:
        for name,r in report.get("models",{}).items():metric(rows,name,r.get("scores"))
    return rows

def checkpoint_rows(report,run_id):
    out=[];seen=set()
    def walk(obj,label=""):
        if isinstance(obj,dict):
            if isinstance(obj.get("adapter"),str) and isinstance(obj.get("files"),dict):
                path=obj["adapter"]
                if path not in seen:
                    seen.add(path)
                    out.append({"id":run_id+" / "+label,"path":path,"run":run_id,
                                "label":label,"exists":Path(path).is_dir(),
                                "digest":obj["files"].get("adapters.safetensors","")})
            else:
                for k,v in obj.items():walk(v,label+"/"+str(k) if label else str(k))
        elif isinstance(obj,list):
            for i,v in enumerate(obj):walk(v,label+"/"+str(i))
    walk(report)
    return out

def index(root):
    items=[];checkpoints=[];warnings=[]
    for sub,kind in COLLECTIONS.items():
        for p in (root/sub).glob("*/report.json"):
            r=read(p)
            if not isinstance(r,dict):
                warnings.append("Unreadable report: "+str(p));continue
            rid=p.parent.name
            accepted=sum(int(a.get("accepted",False)) for g in r.get("generations",[]) for a in g.get("arms",{}).values())
            attempts=sum(len(g.get("arms",{})) for g in r.get("generations",[]))
            if sub=="repair_trials":attempts=len(r.get("candidates",{}))
            stages=[]
            for generation in r.get("generations",[]):
                for arm,entry in generation.get("arms",{}).items():
                    gate=entry.get("screen",{});pair=gate.get("paired",{})
                    stages.append({"id":str(generation.get("generation"))+"/"+arm,"generation":generation.get("generation",0),"arm":arm,
                        "accepted":bool(entry.get("accepted")),"delta":pair.get("delta"),"p_value":pair.get("p_one_sided")})
            title=r.get("command",kind)
            run_kind="Qualification" if sub=="runs" and title=="qualify" else kind
            warning=str(r.get("warning") or "")
            # Corrected ARC results are a separate diagnostic, never overwrite originals.
            regrade=read(p.parent/"regrade-v2/report.json")
            metrics=collect_metrics(r)
            corrected=False
            if isinstance(regrade,dict) and regrade.get("original_report_sha256")==lab.sha(p):
                metrics=[]
                for name,m in regrade.get("models",{}).items():metric(metrics,name,m.get("explicit_choice"))
                corrected=True
                correction_warning=str(regrade.get("warning") or "")
                if correction_warning:
                    warning=" ".join(filter(None,(warning,correction_warning)))
            items.append({"id":rid,"kind":run_kind,"title":str(title),"path":str(p.parent),
                "modified":p.stat().st_mtime,"complete":bool(r.get("complete")),"error":str(r.get("error") or ""),
                "protocol":str(r.get("protocol") or ""),"warning":warning,
                "seed":r.get("seed"),"metrics":metrics,"attempts":attempts,"accepted":accepted,"stages":stages,
                "corrected":corrected,"selected":str(r.get("selected") or ""),
                "source":str(r.get("founder_run") or r.get("source_run") or r.get("founder") or "") if not isinstance(r.get("founder"),dict) else str(r.get("founder_run") or "")})
            checkpoints.extend(checkpoint_rows(r,rid))
    items.sort(key=lambda r:r["modified"],reverse=True)
    unique={}
    for c in checkpoints:unique.setdefault(c["path"],c)
    return items,list(unique.values()),warnings

def snapshot(root):
    for target in (root.parent, root):
        if target.exists() and not target.is_dir():
            raise ValueError(f"Workspace path is a file: {target}. Choose a directory in Settings.")
    items,models,warnings=index(root)
    active=locked(root);status=read(root/"status.json",{}) or {}
    logfile=status.get("worker_log")
    worker=""
    if active and isinstance(logfile,str):
        p=Path(logfile)
        if p.resolve().is_relative_to(root.resolve()):worker=tail(p)
    try:
        import shutil
        disk=shutil.disk_usage(root if root.exists() else root.parent if root.parent.exists() else Path.home()).free
    except OSError:disk=0
    memory=None
    try:
        import psutil
        memory=psutil.virtual_memory().available
    except ImportError:pass
    models_ready=[p.parent.name for p in (root/"models").glob("*/receipt.json")]
    logs=sorted((root/"desktop_jobs").glob("*.log"),key=lambda p:p.stat().st_mtime,reverse=True)
    recent=[{"id":p.name,"path":str(p),"modified":p.stat().st_mtime} for p in logs[:30]]
    try: civilization=v8.snapshot(root,items)
    except (ValueError,KeyError,TypeError,OSError) as e:
        civilization=None;warnings.append("Civilization state unreadable: "+str(e))
    return {"civilization":civilization,"root":str(root),"active":active,"logs":recent,"latest_log":tail(logs[0],24000) if logs else "","worker":worker,"worker_path":str(logfile or "") if active else "",
            "runs":items,"checkpoints":models,"warnings":warnings,"models_ready":models_ready,
            "disk_free":disk,"memory_available":memory,"python":sys.executable,
            "platform":platform.machine(),"time":time.time()}

def valid_id(value,prefix):
    if not value.startswith(prefix) or not value[len(prefix):].isalnum():raise ValueError("Invalid source run ID")
    return value

def command(a):
    common=["--seed",str(a.seed),"--minutes",str(a.minutes),"--max-tokens",str(a.tokens)]
    if a.job=="qualify":return ["v7_lab.py","qualify","--cases",str(a.cases),*common]
    if a.job=="learn":return ["v7_lab.py","learn","--model","smol3B","--steps",str(a.steps),"--cases",str(a.cases),*common]
    if a.job=="school":return ["v7_school.py","--founder",valid_id(a.source,"learn-"),"--rounds",str(a.rounds),"--steps",str(a.steps),"--cases",str(a.cases),*common]
    if a.job=="repair":
        args=["v7_repair.py","--founder",valid_id(a.source,"learn-"),"--steps",str(a.steps),"--cases",str(a.cases),*common]
        if a.secondary:args+=["--exclude-school",valid_id(a.secondary,"school-")]
        return args
    if a.job=="public":return ["v7_public.py","--model","smol3B","--run",valid_id(a.source,"learn-"),"--count",str(a.count),*common]
    if a.job=="order":return ["v7_order_audit.py","--founder",valid_id(a.source,"learn-"),"--repair",valid_id(a.secondary,"repair-"),"--groups",str(a.count),*common]
    if a.job=="regrade":return ["v7_regrade.py","--audit",valid_id(a.source,"audit-")]
    raise ValueError("Unknown operation")

def lookup_checkpoint(path,root=ROOT):
    path=Path(path).resolve()
    if not path.is_relative_to(root.resolve()):raise ValueError("Checkpoint outside workspace")
    def find(obj):
        if isinstance(obj,dict):
            if isinstance(obj.get("adapter"),str) and isinstance(obj.get("files"),dict) and Path(obj["adapter"]).resolve()==path:return obj
            for v in obj.values():
                result=find(v)
                if result:return result
        elif isinstance(obj,list):
            for v in obj:
                result=find(v)
                if result:return result
    for sub in COLLECTIONS:
        for report in (root/sub).glob("*/report.json"):
            r=read(report,{})
            rec=find(r)
            if rec:
                lab.verify_version(rec)
                return rec,r.get("receipt")
    raise ValueError("Checkpoint not registered")

def test_model_locked(adapter,prompt,deadline):
    if platform.system()!="Darwin" or platform.machine()!="arm64":raise RuntimeError("Apple Silicon macOS is required")
    if not prompt.strip() or len(prompt)>4000:raise ValueError("Enter 1–4000 characters")
    import v7_lab as v7
    lab.check(deadline)
    rec,source_receipt=lookup_checkpoint(adapter) if adapter else (None,None)
    if rec and (not source_receipt or source_receipt.get("repo")!=v7.MODELS["smol3B"]):
        raise ValueError("This console supports SmolLM3 adapters only")
    model,receipt=v7.prepare_model("smol3B",deadline)
    if rec and source_receipt!=receipt:raise ValueError("Checkpoint base revision mismatch")
    with tempfile.TemporaryDirectory(prefix="test-",dir=ROOT) as tmp:
        folder=Path(tmp);inp=folder/"input.json";out=folder/"output.json"
        lab.atomic(inp,[{"id":0,"family":"chat","prompt":prompt}])
        args=[sys.executable,str(v7.HERE),"_worker","--model-path",str(model),"--input",str(inp),"--output",str(out),
            "--seed","1729","--max-tokens","384","--system-message",v7.system_message("smol3B")]
        if rec:args+=["--adapter",str(lab.verify_version(rec))]
        lab.child(args,folder/"worker.log",deadline)
        result=lab.read(out)[0]
        return {"output":result["output"],"seconds":result["seconds"],"possibly_truncated":result["possibly_truncated"]}

def test_model(adapter,prompt):
    lab.ROOT=ROOT
    with lab.exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        return test_model_locked(adapter,prompt,time.monotonic()+300)

def verify_citizen_adapter(adapter):
    import v7_lab as v7
    rec,receipt=lookup_checkpoint(adapter)
    if not receipt or receipt.get("repo")!=v7.MODELS["smol3B"]:
        raise ValueError("Choose a compatible SmolLM3 adapter")
    return rec

def run_council():
    lab.ROOT=ROOT
    with lab.exclusive():
        (ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+300
        runs,_,_=index(ROOT)
        return v8.council(ROOT,runs,lambda a,p:test_model_locked(a,p,deadline))

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="action",required=True)
    s.add_parser("snapshot");s.add_parser("stop")
    v=s.add_parser("verify");v.add_argument("path")
    t=s.add_parser("test");t.add_argument("--adapter",default="")
    c=s.add_parser("city");c.add_argument("operation",choices=("found","settings","configure","ask","forget","export","import","council"));c.add_argument("--citizen",default="");c.add_argument("--run",default="");c.add_argument("--file",default="")
    j=s.add_parser("run");j.add_argument("job",choices=("qualify","learn","school","repair","public","order","regrade"))
    j.add_argument("--source",default="");j.add_argument("--secondary",default="")
    for k,d in (("seed",1729),("minutes",90),("tokens",192),("cases",120),("steps",150),("rounds",3),("count",100)):
        j.add_argument("--"+k,type=int,default=d)
    a=p.parse_args()
    if a.action=="snapshot":print(json.dumps(snapshot(ROOT)));return
    if a.action=="stop":
        if locked(ROOT):(ROOT/"stop").touch()
        print("Stop requested" if locked(ROOT) else "No active V7 job");return
    if a.action=="verify":
        rec,_=lookup_checkpoint(a.path)
        print("Verified adapter manifest: "+rec["adapter"]);return
    if a.action=="test":
        print(json.dumps(test_model(a.adapter,sys.stdin.read(4001))));return
    if a.action=="city":
        op=a.operation
        if op in ("found","settings","configure","ask"):
            data=json.loads(sys.stdin.read(24000))
            if not isinstance(data,dict):raise ValueError("Expected JSON object")
        if op=="found":v8.found(ROOT,data["name"],data["theme"],data["budget"])
        elif op=="settings":v8.update_settings(ROOT,data["name"],data["theme"],data["budget"])
        elif op=="configure":v8.configure(ROOT,a.citizen,data["name"],data["adapter"],verify_citizen_adapter)
        elif op=="ask":
            runs,_,_=index(ROOT)
            result=v8.ask(ROOT,a.citizen,data["question"],data.get("remember") is True,runs,test_model)
            print(json.dumps(result));return
        elif op=="council":print(json.dumps(run_council()));return
        elif op=="forget":v8.forget(ROOT,a.citizen)
        elif op=="export":
            runs,_,_=index(ROOT)
            run=next((r for r in runs if r["id"]==a.run),None)
            if not run:raise ValueError("Unknown run")
            print(str(v8.contribution(ROOT,run,Path(run["path"])/"report.json")));return
        elif op=="import":v8.import_contribution(ROOT,a.file)
        print("Saved locally");return
    if locked(ROOT):raise RuntimeError("A V7 operation is already active")
    args=command(a)
    # Fixed scripts, inherited environment, no shell interpretation.
    raise SystemExit(subprocess.call([sys.executable,"-u",str(HERE/args[0]),*args[1:]]))

if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
