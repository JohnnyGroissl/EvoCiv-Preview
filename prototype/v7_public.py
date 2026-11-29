"""Audit a frozen V7 run on pinned public tests, never feed results into training."""
import argparse
import importlib.metadata as metadata
import json
import platform
import sys
import time
import uuid
from pathlib import Path
import fast_research as lab
import public_benchmark as pb
import v7_lab as v7

PROTOCOL="v7-independent-public-v1"
ROOT=lab.ROOT.parent/"v7_foundation"

def frozen_models(folder,model_key):
    """Only allow the exact development-selected checkpoints of a completed run."""
    report=lab.read(folder/"report.json")
    if not report or not report.get("complete") or report.get("command")!="learn" or report.get("protocol")!=v7.PROTOCOL:
        raise ValueError("A complete V7 learning run is required")
    if report["model"]!=model_key:raise ValueError("Source run model mismatch")
    if set(report.get("selected",{}))!={"answer","reasoning"}:raise ValueError("Missing selected recipes")
    if set(report.get("datasets",{}))!={"train","valid","dev","holdout"}:
        raise ValueError("Missing dataset provenance")
    for name,digest in report["datasets"].items():
        if lab.sha(folder/(name+".json"))!=digest:raise ValueError("Dataset digest mismatch")
    models={"base":None}
    for kind,label in report["selected"].items():
        if label not in {kind+"-1e-05",kind+"-0.0001"}:raise ValueError("Unexpected selected recipe")
        candidate=report["candidates"][label]
        if candidate["reasoning"]!=(kind=="reasoning"):raise ValueError("Recipe selection mismatch")
        rec=candidate["checkpoint"]
        if Path(rec["adapter"]).resolve()!= (folder/label/"adapter").resolve():
            raise ValueError("Adapter not located in the frozen run")
        models[kind]=rec
    return report,models

def raw_inputs(suite):
    return [{"id":r["id"],"family":r["family"],"prompt":r["prompt"]} for r in suite]

def fetch_command(state_root):
    return [sys.executable,str(Path(pb.__file__).resolve()),"_fetch","--state-root",str(state_root)]

def run(args):
    if sys.platform!="darwin" or platform.machine()!="arm64":raise RuntimeError("Requires Apple Silicon macOS")
    if not 12<=args.count<=200 or not 5<=args.minutes<=180 or not 64<=args.max_tokens<=384:
        raise ValueError("Invalid public audit budget")
    lab.ROOT=ROOT
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        if args.run and (not args.run.startswith("learn-") or not args.run[6:].isalnum()):
            raise ValueError("Use a learning run directory name, not a path")
        source=ROOT/"runs"/args.run if args.run else None
        models={"base":None};source_hash=None;source_report=None
        if source:
            source_report,models=frozen_models(source,args.model)
            source_hash=lab.sha(source/"report.json")
        folder=ROOT/"public_audits"/("audit-"+uuid.uuid4().hex[:10]);folder.mkdir(parents=True)
        report={"protocol":PROTOCOL,"complete":False,"model":args.model,"source_run":args.run,
                "source_sha256":source_hash,"seed":args.seed,"count_per_dataset":args.count,
                "max_tokens":args.max_tokens,"sources":pb.SOURCES,"models":{},
                "warning":pb.WARNING+" These scores never select training recipes or promote models.",
                "engine":{p.name:lab.sha(p) for p in (Path(__file__),Path(pb.__file__),Path(v7.__file__))}}
        def save():lab.atomic(folder/"report.json",report)
        save()
        print("Audit directory:",folder,flush=True)
        try:
            report["runtime"]={p:metadata.version(p) for p in ("mlx","mlx-lm","pyarrow")}
            model,receipt=v7.prepare_model(args.model,deadline)
            if source_report and receipt!=source_report["receipt"]:raise ValueError("Base revision mismatch")
            report["receipt"]=receipt;report["system_message"]=v7.system_message(args.model);save()
            for rec in models.values():lab.verify_version(rec)
            lab.child(fetch_command(ROOT),folder/"download.log",deadline,offline=False)
            suite=pb.make_suite(args.count,args.seed)
            lab.atomic(folder/"suite.json",suite);report["suite_sha256"]=lab.sha(folder/"suite.json")
            question_file=folder/"questions.json";lab.atomic(question_file,raw_inputs(suite));save()
            all_rows={}
            for name,rec in models.items():
                output=folder/(name+".raw.json")
                cmd=[sys.executable,str(v7.HERE),"_worker","--model-path",str(model),"--input",str(question_file),
                    "--output",str(output),"--seed",str(args.seed),"--max-tokens",str(args.max_tokens)]
                if rec:cmd+=["--adapter",str(lab.verify_version(rec))]
                system=v7.system_message(args.model)
                if system:cmd+=["--system-message",system]
                print("Public audit:",name,flush=True)
                lab.child(cmd,folder/(name+".log"),deadline)
                raw=lab.read(output)
                graded=pb.grade(suite,[{**r,"output_tokens":r.get("output_tokens_estimate")} for r in raw])
                lab.atomic(folder/(name+".graded.json"),graded)
                all_rows[name]=graded
                report["models"][name]={"scores":pb.summarize(graded),"checkpoint":rec,
                    "possibly_truncated":sum(r["possibly_truncated"] for r in raw),"raw_sha256":lab.sha(output)}
                save()
            report["paired"]={name:pb.paired(rows,all_rows["base"]) for name,rows in all_rows.items() if name!="base"}
            if source and source_hash!=lab.sha(source/"report.json"):raise ValueError("Source report changed")
            report["complete"]=True;save()
        except BaseException as exc:
            report["error"]=str(exc);save();raise
        finally:
            print("Audit report:",folder/"report.json",flush=True)
        print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model",choices=v7.MODELS,required=True)
    p.add_argument("--run",help="Optional completed learn-* run; otherwise audit frozen base only")
    p.add_argument("--count",type=int,default=48)
    p.add_argument("--seed",type=int,default=pb.SEED)
    p.add_argument("--minutes",type=int,default=45)
    p.add_argument("--max-tokens",type=int,default=256)
    a=p.parse_args();run(a)
if __name__=="__main__":main()
