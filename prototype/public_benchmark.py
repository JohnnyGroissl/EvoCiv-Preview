"""Independent public test-set comparison. Never used by training or model promotion."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import importlib.metadata as metadata
import json
import math
from pathlib import Path
import random
import re
import signal
import sys
import time
import uuid
import fast_research as lab

SOURCES={
    "gsm8k":{"repo":"openai/gsm8k","revision":"cc7b047b6e5bb11b4f1af84efc572db110a51b3c",
             "file":"main/test-00000-of-00001.parquet","sha256":"ee7b8da9e381df27b9e3f7758a159ab2bdaa4dbaa910546cbbc47e0cb44e4f59",
             "license":"MIT","expected_rows":1319},
    "arc_easy":{"repo":"allenai/ai2_arc","revision":"210d026faf9955653af8916fad021475a3f00453",
                "file":"ARC-Easy/test-00000-of-00001.parquet","sha256":"4160597d618ae851c7eb04e281574f3f654776216ac6b6641588d64527b47177",
                "license":"CC-BY-SA-4.0","expected_rows":2376},
}
PROTOCOL="public-test-greedy-v1"
SEED=713041
WARNING="Public test sets may occur in pretraining; fixed small subsets and custom prompting are exploratory, not official leaderboard scores or broad intelligence proof."

def root():return lab.ROOT/"public_benchmark"
def cached(name,state_root=None):
    directory=root() if state_root is None else Path(state_root)/"public_benchmark"
    return directory/"datasets"/(name+".parquet")

def fetch(state_root=None):
    from huggingface_hub import hf_hub_download
    import shutil
    for name,src in SOURCES.items():
        dst=cached(name,state_root);dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.is_file() and lab.sha(dst)==src["sha256"]:continue
        path=hf_hub_download(src["repo"],filename=src["file"],repo_type="dataset",revision=src["revision"],token=False)
        if lab.sha(Path(path))!=src["sha256"]:raise RuntimeError("Upstream dataset digest mismatch: "+name)
        tmp=dst.with_suffix(".partial")
        shutil.copyfile(path,tmp)
        tmp.replace(dst)

def number(text):
    # Strict scalar grammar; no expression evaluation or guessing from arbitrary digits.
    s=text.strip()
    if "," in s and not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?",s):return None
    s=s.replace(",","")
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)",s):return None
    try:return Decimal(s)
    except InvalidOperation:return None

def parse_record(name,row,i):
    q=row["question"].strip()
    if not q:raise ValueError("Empty question")
    if name=="gsm8k":
        answer=row["answer"].rsplit("####",1)
        if len(answer)!=2 or number(answer[-1]) is None:raise ValueError("Unexpected GSM8K answer")
        return {"id":f"gsm8k:{i}","family":name,"prompt":q+"\nSolve the problem. Finish with a separate line: Final answer: <number>.",
                "answer":answer[-1].strip(),"max_tokens":192}
    choices=row["choices"]
    if isinstance(choices,list):
        labels=[x["label"] for x in choices];texts=[x["text"] for x in choices]
    else:
        labels=choices["label"];texts=choices["text"]
    if len(labels)!=len(texts) or len(set(labels))!=len(labels) or len(labels)<2 or row["answerKey"] not in labels:
        raise ValueError("Malformed ARC options")
    # Map source labels to consistent A/B/C/... answer tokens.
    if len(labels)>8:raise ValueError("Unexpected number of options")
    letters=[chr(65+j) for j in range(len(labels))]
    options="\n".join(f"{l}. {t}" for l,t in zip(letters,texts))
    return {"id":f"arc_easy:{row['id']}","family":name,"prompt":q+"\n"+options+"\nReply with only the letter of the correct option.",
            "answer":letters[labels.index(row["answerKey"])],"max_tokens":24}

def sample(name,rows,count,seed):
    if count>len(rows):raise ValueError("Insufficient test rows")
    # Stable ordering and independent seed streams; nested subsets are comparable only at identical size.
    indices=random.Random(seed).sample(range(len(rows)),count)
    return [parse_record(name,rows[i],i) for i in indices]

def make_suite(count,seed):
    import pyarrow.parquet as pq
    result=[]
    for name,src in SOURCES.items():
        path=cached(name)
        if not path.is_file() or lab.sha(path)!=src["sha256"]:
            raise RuntimeError("Dataset not prepared or integrity mismatch; import public benchmarks first")
        rows=pq.read_table(path).to_pylist()
        if len(rows)!=src["expected_rows"]:raise ValueError("Unexpected dataset size: "+name)
        result.extend(sample(name,rows,count,seed))
    if len({r["id"] for r in result})!=len(result):raise ValueError("Duplicate benchmark ID")
    return result

def extract_output(family,output):
    text=output.strip()
    markers=list(re.finditer(r"(?im)^\s*(?:final answer|answer)\s*:\s*(.*?)\s*$",text))
    if markers:
        if len(markers)!=1 or text[markers[0].end():].strip():return None
        text=markers[0].group(1).strip()
    text=text.strip().strip("*").strip().rstrip("!").strip()
    if family=="arc_easy":
        m=re.fullmatch(r"\(?([A-H])\)?\.?",text,re.I)
        return m.group(1).upper() if m else None
    # Allow trailing sentence period only after a complete scalar.
    if text.endswith("."):text=text[:-1]
    return number(text)

def grade(suite,outputs):
    if len(outputs)!=len(suite) or [x["id"] for x in outputs]!=[r["id"] for r in suite]:
        raise ValueError("Incomplete or reordered worker output")
    rows=[]
    for r,x in zip(suite,outputs):
        if not isinstance(x.get("output"),str):raise ValueError("Invalid worker output")
        actual=extract_output(r["family"],x["output"])
        expected=number(r["answer"]) if r["family"]=="gsm8k" else r["answer"]
        rows.append({"id":r["id"],"family":r["family"],"correct":actual is not None and actual==expected,
                     "parsed":actual is not None,"output":x["output"],"prompt_tokens":x.get("prompt_tokens"),
                     "output_tokens":x.get("output_tokens"),"seconds":x.get("seconds")})
    return rows

def arc_choice(prompt,output):
    """Score an explicit option selection separately from letter-only compliance.

    Match the option text against the question, never the reference answer.
    Reject conflicting explicit selections; ignore ordinary explanatory prose.
    """
    options=dict(re.findall(r"(?m)^([A-H])\.\s+([^\n]+)$",prompt))
    def normalize_text(s):
        return " ".join(s.strip().strip("*").strip().rstrip(".!").split()).casefold()
    def choice(line):
        line=line.strip().strip("*").strip()
        line=re.sub(r"(?i)^(?:final answer|answer)\s*:\s*","",line)
        m=re.fullmatch(r"\(?([A-H])\)?\.?",line,re.I)
        if m:
            label=m.group(1).upper()
            return label if label in options else None
        m=re.fullmatch(r"\(?([A-H])\)?[.):]\s+(.+)",line,re.I)
        if m:
            label=m.group(1).upper()
            if label in options and normalize_text(m.group(2))==normalize_text(options[label]):
                return label
        return None
    lines=[s.strip() for s in output.splitlines() if s.strip()]
    if not lines:return None
    selected=[]
    first=choice(lines[0])
    if first:selected.append(first)
    for line in lines[1:]:
        # A later explicit answer marker or complete option can contradict the first.
        if re.match(r"(?i)^(?:final answer|answer)\s*:",line):
            c=choice(line)
            if c is None:return None
            selected.append(c)
        elif re.match(r"^[A-H][.):]\s+",line):
            c=choice(line)
            if c:selected.append(c)
    if not first and not any(re.match(r"(?i)^(?:final answer|answer)\s*:",s) for s in lines[1:]):
        return None
    return selected[0] if selected and len(set(selected))==1 else None

def grade_capability(suite,outputs):
    rows=grade(suite,outputs)
    for reference,row in zip(suite,rows):
        row["strict_correct"]=row["correct"]
        row["strict_parsed"]=row["parsed"]
        if row["family"]=="arc_easy":
            actual=arc_choice(reference["prompt"],row["output"])
            row["parsed"]=actual is not None
            row["correct"]=actual is not None and actual==reference["answer"]
    return rows

def wilson(k,n):
    if not n:raise ValueError("Empty group")
    p=k/n;z=1.959963984540054;den=1+z*z/n
    mid=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,mid-half),min(1,mid+half)]

def summarize(rows):
    groups={}
    for family in SOURCES:
        part=[r for r in rows if r["family"]==family]
        n=len(part);k=sum(r["correct"] for r in part)
        groups[family]={"n":n,"correct":k,"accuracy":k/n,"wilson_95":wilson(k,n),
                        "unparsed":sum(not r["parsed"] for r in part),
                        "generation_seconds":sum(r.get("seconds") or 0 for r in part),
                        "prompt_tokens":sum(r.get("prompt_tokens") or 0 for r in part),
                        "output_tokens":sum(r.get("output_tokens") or 0 for r in part)}
    return groups

def paired(candidate,base):
    if [x["id"] for x in candidate]!=[x["id"] for x in base]:raise ValueError("Comparison mismatch")
    results={}
    for family in SOURCES:
        p=[(a,b) for a,b in zip(candidate,base) if a["family"]==family]
        wins=sum(a["correct"] and not b["correct"] for a,b in p)
        losses=sum(b["correct"] and not a["correct"] for a,b in p)
        n=wins+losses
        tail=sum(math.comb(n,i) for i in range(min(wins,losses)+1))/2**n if n else .5
        results[family]={"delta":(wins-losses)/len(p),"wins":wins,"losses":losses,"p_two_sided":min(1,2*tail)}
    return results

def worker(args):
    from mlx_lm import load,generate
    from mlx_lm.sample_utils import make_sampler
    kw={"adapter_path":args.adapter} if args.adapter else {}
    model,tok=load(args.model,**kw);sampler=make_sampler(temp=0)
    rows=[]
    for i,r in enumerate(lab.read(Path(args.input))):
        # The worker receives only questions and generation limits, never reference answers.
        if set(r)!={"id","prompt","max_tokens"}:raise ValueError("Unexpected inference input")
        prompt=tok.apply_chat_template([{"role":"user","content":r["prompt"]}],tokenize=False,add_generation_prompt=True)
        start=time.monotonic()
        out=generate(model,tok,prompt=prompt,max_tokens=r["max_tokens"],sampler=sampler).strip()
        rows.append({"id":r["id"],"output":out,"seconds":time.monotonic()-start,
                     "prompt_tokens":len(tok.encode(prompt)),"output_tokens":len(tok.encode(out))})
        print(f"Benchmark question {i+1}",flush=True)
    lab.atomic(Path(args.output),rows)

def prepare(args):
    if not 1<=args.minutes<=15:raise ValueError("Invalid import budget")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        root().mkdir(parents=True,exist_ok=True)
        lab.status(state="running",stage="Importing independent test sets",started=time.time(),error=None,worker_log=None)
        try:
            lab.child([sys.executable,str(Path(__file__).resolve()),"_fetch"],root()/"download.log",time.monotonic()+args.minutes*60,offline=False)
            lab.status(state="completed",stage="idle",worker_log=None)
        except (InterruptedError,KeyboardInterrupt):
            lab.status(state="stopped",stage="idle",worker_log=None)
        except Exception as e:
            lab.status(state="failed",stage="idle",worker_log=None,error=str(e));raise

def run(args):
    if not 5<=args.minutes<=180 or not 1<=args.count<=200:raise ValueError("Invalid benchmark budget")
    with lab.exclusive():
        (lab.ROOT/"stop").unlink(missing_ok=True)
        deadline=time.monotonic()+args.minutes*60
        folder=root()/"runs"/uuid.uuid4().hex[:12];folder.mkdir(parents=True)
        report={"protocol":PROTOCOL,"seed":args.seed,"count_per_dataset":args.count,"sources":SOURCES,"warning":WARNING,
                "models":{},"complete":False}
        lab.status(state="running",stage="Preparing independent evaluation",started=time.time(),error=None,worker_log=None)
        lab.atomic(folder/"report.json",report)
        try:
            model=lab.setup(deadline)
            receipt=lab.read(lab.ROOT/"base.json")
            report["base_revision"]=receipt["revision"];report["base_files"]=receipt["files"]
            report["runtime"]={p:metadata.version(p) for p in ("mlx","mlx-lm","pyarrow")}
            report["evaluator_sha256"]=lab.sha(Path(__file__))
            suite=make_suite(args.count,args.seed)
            lab.atomic(folder/"suite.json",suite);report["suite_sha256"]=lab.sha(folder/"suite.json")
            question_file=folder/"questions.json"
            lab.atomic(question_file,[{k:r[k] for k in ("id","prompt","max_tokens")} for r in suite])
            models=[("base",None,None)]
            if args.lineage=="v4":
                from three_loop import record
                rec=record("champion.json")
            elif args.lineage=="civilization":
                from civilization import load_state
                rec=load_state()["student"]
            elif args.lineage=="v2":rec=lab.read(lab.ROOT/"champion.json")
            else:rec=None
            if args.lineage!="base" and not rec:raise RuntimeError("No promoted checkpoint in selected lineage; use --lineage base")
            if rec:models.append(("champion",lab.verify_version(rec),rec))
            all_rows={}
            for name,adapter,rec in models:
                lab.status(stage="Public benchmark: "+name)
                output=folder/(name+".outputs.json")
                cmd=[sys.executable,str(Path(__file__).resolve()),"_worker","--model",str(model),"--input",str(question_file),"--output",str(output)]
                if adapter:cmd+=["--adapter",str(adapter)]
                lab.child(cmd,folder/(name+".log"),deadline)
                graded=grade(suite,lab.read(output))
                lab.atomic(folder/(name+".graded.json"),graded)
                all_rows[name]=graded
                report["models"][name]={"id":rec["id"] if rec else "base","adapter_files":rec["files"] if rec else None,"scores":summarize(graded)}
                lab.atomic(folder/"report.json",report)
            if "champion" in all_rows:report["paired"]=paired(all_rows["champion"],all_rows["base"])
            report["complete"]=True
            lab.atomic(folder/"report.json",report)
            lab.status(state="completed",stage="idle",worker_log=None)
            print(json.dumps(report,indent=2));print("Report:",folder/"report.json")
        except (InterruptedError,KeyboardInterrupt):
            report["error"]="Stopped";lab.atomic(folder/"report.json",report);lab.status(state="stopped",stage="idle",worker_log=None)
        except Exception as e:
            report["error"]=str(e);lab.atomic(folder/"report.json",report)
            lab.status(state="timeout" if isinstance(e,TimeoutError) else "failed",stage="idle",worker_log=None,error=str(e));raise

def snapshot():
    # No questions, reference answers or raw completions are fed to the research planner.
    paths=sorted((root()/"runs").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True)[:10]
    return {"prepared":all(cached(k).is_file() for k in SOURCES),"reports":[lab.read(p) for p in paths]}

def add_run_args(p):
    p.add_argument("--lineage",choices=["base","v2","v4","civilization"],default="v4")
    p.add_argument("--count",type=int,default=24)
    p.add_argument("--seed",type=int,default=SEED)
    p.add_argument("--minutes",type=int,default=45)

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    prepare_parser=sub.add_parser("prepare");prepare_parser.add_argument("--minutes",type=int,default=5)
    r=sub.add_parser("run");add_run_args(r)
    sub.add_parser("status");f=sub.add_parser("_fetch");f.add_argument("--state-root",type=Path)
    w=sub.add_parser("_worker")
    for field in ("model","input","output"):w.add_argument("--"+field,required=True)
    w.add_argument("--adapter")
    a=p.parse_args()
    if a.command=="prepare":prepare(a)
    elif a.command=="run":run(a)
    elif a.command=="status":print(json.dumps(snapshot()))
    elif a.command=="_fetch":fetch(a.state_root)
    else:worker(a)
if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
