"""V8 product layer: persistent role identities, bounded real inference, evidence exchange.
No simulated training, autonomous execution, network sharing, or fabricated scores.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import re
import stat
import time
import uuid
from pathlib import Path
import fast_research as lab

VERSION=1
ROLES=(
    ("atlas","Atlas","Researcher","laboratory","Analyze evidence and propose falsifiable experiments."),
    ("lyra","Lyra","Teacher","academy","Design diverse lessons and preserve acquired skills."),
    ("nova","Nova","Engineer","workshop","Improve reproducibility, efficiency and reliability."),
    ("veritas","Veritas","Evaluator","observatory","Identify confounders, regressions and invalid conclusions."),
    ("echo","Echo","Reporter","press","Explain real results and distinguish findings from hypotheses."),
)
JOBS={"laboratory":"learn","academy":"school","workshop":"repair","observatory":"order","press":"public"}
JOB_DESCRIPTIONS={"qualify":"compare foundation models","learn":"controlled weight training",
    "school":"test cumulative inheritance","repair":"test continuation recipes","public":"audit public benchmarks",
    "order":"test positional shortcut robustness","regrade":"offline correction of prior grading"}
SAFE_DOMAINS={"all","math","ordering","strings","state","planning","rules","gsm8k","arc_easy","all presentations"}
LIMIT=256*1024

def path(root):return root/"civilization_v8"/"city.json"

@contextlib.contextmanager
def edit(root):
    p=path(root);p.parent.mkdir(parents=True,exist_ok=True)
    with (p.parent/"city.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try:
            state=lab.read(p)
            yield state
            if state is not None:lab.atomic(p,state)
        finally:fcntl.flock(f,fcntl.LOCK_UN)

def city(root):
    return lab.read(path(root))

def clean(s,limit):
    if not isinstance(s,str):raise ValueError("Text required")
    s=" ".join(s.split())
    if not s or len(s)>limit or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in s):raise ValueError("Invalid text")
    return s

def found(root,name,theme,budget):
    name=clean(name,48)
    if theme not in ("aurora","ember","verdant") or budget not in (15,45,90):raise ValueError("Invalid founding settings")
    p=path(root);p.parent.mkdir(parents=True,exist_ok=True)
    with (p.parent/"city.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if p.exists():raise ValueError("Civilization already exists in this workspace")
        c={"version":VERSION,"id":uuid.uuid4().hex,"name":name,"theme":theme,"budget":budget,
           "created":time.time(),"citizens":[{"id":i,"name":n,"role":r,"district":d,"mandate":m,
               "adapter":"","interactions":0,"history":[]} for i,n,r,d,m in ROLES],"contributions":[],"councils":[]}
        lab.atomic(p,c);return c

def citizen(c,cid):
    if not c:raise ValueError("Found a civilization first")
    return next((x for x in c["citizens"] if x["id"]==cid),None) or (_ for _ in ()).throw(ValueError("Unknown citizen"))

def configure(root,cid,name,adapter,verify):
    name=clean(name,32)
    if adapter:verify(adapter)
    with edit(root) as c:
        x=citizen(c,cid);x["name"]=name;x["adapter"]=adapter

def update_settings(root,name,theme,budget):
    name=clean(name,48)
    if theme not in ("aurora","ember","verdant") or budget not in (15,45,90):raise ValueError("Invalid settings")
    with edit(root) as c:
        if not c:raise ValueError("Found a civilization first")
        c.update(name=name,theme=theme,budget=budget)

def evidence(runs):
    """Only existing reports, no model-generated or imported scores."""
    complete=[r for r in runs if r["complete"]]
    return [
        {"id":"found","title":"Found a civilization","detail":"Create a persistent local research organization.","done":True,"run":""},
        {"id":"qualify","title":"Establish a foundation","detail":"Complete a foundation model qualification.","done":any(r["title"]=="qualify" for r in complete),"run":next((r["id"] for r in complete if r["title"]=="qualify"),"")},
        {"id":"learn","title":"Open the academy","detail":"Complete a controlled weight-training experiment.","done":any(r["id"].startswith("learn-") for r in complete),"run":next((r["id"] for r in complete if r["id"].startswith("learn-")),"")},
        {"id":"public","title":"Invite independent scrutiny","detail":"Complete a public benchmark; this does not imply improvement.","done":any(r["kind"]=="Public benchmark" for r in complete),"run":next((r["id"] for r in complete if r["kind"]=="Public benchmark"),"")},
        {"id":"school","title":"Test inheritance","detail":"Complete a school experiment comparing real descendants.","done":any(r["kind"]=="School" for r in complete),"run":next((r["id"] for r in complete if r["kind"]=="School"),"")},
        {"id":"heir","title":"Verify an improved heir","detail":"At least one descendant passes the existing school gates.","done":any(r["accepted"]>0 for r in complete),"run":next((r["id"] for r in complete if r["accepted"]>0),"")},
    ]

def ask(root,cid,question,remember,runs,infer):
    question=clean(question,2000)
    c=city(root);x=citizen(c,cid)
    # Include only bounded aggregate evidence, never hidden evaluation answers.
    facts=[{"id":r["id"],"kind":r["kind"],"complete":r["complete"],
            "attempts":r["attempts"],"accepted":r["accepted"]} for r in runs[:8]]
    prior=x["history"][-3:] if remember else []
    context=json.dumps(prior,ensure_ascii=False)[-800:]
    prompt=(f"You are {x['name']}, a {x['role']} in a local experimental AI lab. "
            f"Your task: {x['mandate']} You share a foundation model unless an adapter is assigned. "
            "Do not claim work you did not perform. Distinguish proposals from observed evidence. "
            "Do not request execution of arbitrary code. Keep your response concise. "
            f"Recent evidence: {json.dumps(facts)}. Prior optional notes: {context}. User: {question}")
    result=infer(x["adapter"],prompt[:4000])
    answer=str(result["output"])[:8000]
    with edit(root) as latest:
        current=citizen(latest,cid)
        current["interactions"]+=1
        if remember:
            current["history"]=(current["history"]+[{"question":question,"answer":answer,"time":time.time()}])[-20:]
    return {**result,"output":answer}

def forget(root,cid):
    with edit(root) as c:citizen(c,cid)["history"]=[]

def contribution(root,run,report_path):
    if not run["complete"]:raise ValueError("Only completed reports may be exported")
    # Deliberately omit local paths, user identity, prompts, raw outputs, weights and notes.
    data={"schema":"evociv-contribution-v1","run":run["id"],"kind":run["kind"],
          "protocol":run["protocol"],"report_sha256":lab.sha(report_path),
          "metrics":[{"series":m["series"],"domain":m["domain"],"accuracy":m["accuracy"]} for m in run["metrics"]],
          "attempts":run["attempts"],"accepted":run["accepted"],"corrected":run["corrected"],
          "limitations":"Self-reported aggregate evidence. Not independently verified; no ranking or capability claim."}
    validate(data)
    out=root/"civilization_v8"/"exports"/(run["id"]+".json")
    lab.atomic(out,data);return out

def validate(d):
    keys={"schema","run","kind","protocol","report_sha256","metrics","attempts","accepted","corrected","limitations"}
    if not isinstance(d,dict) or set(d)!=keys or d["schema"]!="evociv-contribution-v1":raise ValueError("Unsupported contribution schema")
    if not isinstance(d["run"],str) or not re.fullmatch(r"(?:learn|qualify|school|repair|audit|order)-[a-zA-Z0-9]{1,64}",d["run"]):raise ValueError("Invalid run ID")
    if not isinstance(d["report_sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",d["report_sha256"]):raise ValueError("Invalid report digest")
    for k in ("kind","protocol","limitations"):clean(d[k],500)
    if type(d["attempts"]) is not int or type(d["accepted"]) is not int or not 0<=d["accepted"]<=d["attempts"]<=10000:raise ValueError("Invalid generation counts")
    if type(d["corrected"]) is not bool or not isinstance(d["metrics"],list) or len(d["metrics"])>300:raise ValueError("Invalid metrics")
    for m in d["metrics"]:
        if not isinstance(m,dict) or set(m)!={"series","domain","accuracy"}:raise ValueError("Invalid metric")
        clean(m["series"],100)
        if not isinstance(m["domain"],str) or m["domain"] not in SAFE_DOMAINS or type(m["accuracy"]) not in (float,int) or not 0<=m["accuracy"]<=1:raise ValueError("Invalid score")
    return d

def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate JSON field")
        fields[key] = value
    return fields


def import_contribution(root,source):
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Choose a regular JSON contribution file")
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Contribution exceeds size limit")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("Contribution must be valid UTF-8 JSON with unique fields") from None
    d = validate(data)
    digest=hashlib.sha256(json.dumps(d,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    with edit(root) as c:
        if not c:raise ValueError("Found a civilization first")
        if any(x["id"]==digest for x in c["contributions"]):return
        if len(c["contributions"])>=100:raise ValueError("Local contribution library is full")
        c["contributions"].append({"id":digest,"run":d["run"],"kind":d["kind"],"protocol":d["protocol"],
                                  "metrics":d["metrics"],"verified":False,"imported":time.time()})

def available_jobs(runs):
    completed=[r for r in runs if r["complete"]]
    founder=next((r["id"] for r in completed if r["id"].startswith("learn-")),"")
    repair=next((r["id"] for r in completed if r["id"].startswith("repair-")),"")
    audit=next((r["id"] for r in completed if r["id"].startswith("audit-")),"")
    jobs=["qualify","learn"]
    if founder:jobs.extend(("school","repair","public"))
    if founder and repair:jobs.append("order")
    if audit:jobs.append("regrade")
    return jobs

def vote_from_output(output,allowed):
    # A single explicit decision, never execute arbitrary model-generated commands.
    matches=[]
    for line in output.splitlines():
        line=line.strip()
        if len(line)>4 and line.startswith("**") and line.endswith("**"):
            line=line[2:-2].strip()
        label,_,choice=line.partition(":")
        if label.upper()=="VOTE":
            job,separator,description=choice.strip().lower().partition(":")
            job=job.strip()
            if separator and description.strip()!=JOB_DESCRIPTIONS.get(job):
                job=""
            matches.append(job)
    return matches[0] if len(matches)==1 and matches[0] in allowed else ""

def council(root,runs,infer):
    """Three real role consultations; evaluator sees earlier proposed votes.
    The result is advisory and cannot launch a job or promote a checkpoint.
    """
    c=city(root)
    if not c:raise ValueError("Found a civilization first")
    jobs=available_jobs(runs)
    facts=[{"id":r["id"],"kind":r["kind"],"complete":r["complete"],"attempts":r["attempts"],
            "accepted":r["accepted"]} for r in runs[:8]]
    entry={"id":uuid.uuid4().hex,"created":time.time(),"complete":False,"votes":[],"recommended":"","error":""}
    try:
        for cid in ("atlas","lyra","veritas"):
            x=citizen(c,cid)
            review=entry["votes"] if cid=="veritas" else []
            prompt=(f"You are {x['name']}, {x['role']}. {x['mandate']} "
                "Choose exactly one available research job. Explain one reason and one uncertainty. "
                "Do not claim that an experiment has been run or that a result is verified. "
                f"Available jobs: {json.dumps({j:JOB_DESCRIPTIONS[j] for j in jobs})}. "
                f"Recent aggregate evidence: {json.dumps(facts)}. Prior proposals for review: {json.dumps(review)[-700:]}. "
                "Finish with a separate line VOTE: jobname, using one exact available job identifier.")
            result=infer(x["adapter"],prompt[:4000])
            output=str(result["output"])[:4000]
            entry["votes"].append({"citizen":cid,"name":x["name"],"role":x["role"],"output":output,
                                   "choice":vote_from_output(output,jobs),"seconds":float(result["seconds"])})
        counts={j:sum(v["choice"]==j for v in entry["votes"]) for j in jobs}
        winners=[j for j,n in counts.items() if n>=2]
        entry["recommended"]=winners[0] if len(winners)==1 else ""
        entry["complete"]=True
    except Exception as e:
        entry["error"]=str(e)[:500]
    with edit(root) as latest:
        latest["councils"]=(latest.get("councils",[])+[entry])[-20:]
    return entry

def snapshot(root,runs):
    c=city(root)
    if not c:return None
    return {**c,"councils":c.get("councils",[]),"missions":evidence(runs)}
