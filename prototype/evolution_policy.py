"""Bounded heritable research genomes, mutation and evidence-based selection.

No model-supplied code, commands or evaluation modification. A child inherits
the parent's neural adapter; the genome only controls curriculum selection.
"""
import math
import random

DEFAULT={"strategy":"repair","replay":6,"level":3}
STRATEGIES=("repair","balanced","hard_failure","frontier")

def validate(genome):
    if set(genome)!=set(DEFAULT) or genome["strategy"] not in STRATEGIES:
        raise ValueError("Invalid research genome")
    if type(genome["replay"]) is not int or genome["replay"] not in (3,6,9):
        raise ValueError("Invalid replay allocation")
    if type(genome["level"]) is not int or genome["level"] not in (2,3,4,5):
        raise ValueError("Invalid difficulty level")
    return dict(genome)

def key(g):
    g=validate(g)
    return (g["strategy"],g["replay"],g["level"])

def neighbors(parent):
    parent=validate(parent)
    for s in STRATEGIES:
        if s!=parent["strategy"]:yield {**parent,"strategy":s}
    for field,limits in (("replay",(3,9)),("level",(2,5))):
        step=3 if field=="replay" else 1
        for d in (-step,step):
            value=parent[field]+d
            if limits[0]<=value<=limits[1]:yield {**parent,field:value}

def propose(parent,history,seed):
    """Explore untested one-field mutations, then favor measured confirmation gains.

    The first experiment is the default genome. History is local to one niche.
    Rewards are bounded developmental measurements, not claims of general gain.
    """
    parent=validate(parent or DEFAULT)
    if not history:return parent,{"kind":"founder","changed":[]}
    candidates=[parent]+list(neighbors(parent))
    rng=random.Random(seed);rng.shuffle(candidates)
    observations={}
    for r in history:
        k=key(r["genome"])
        reward=float(r["reward"])
        if not math.isfinite(reward) or not -1<=reward<=1:raise ValueError("Invalid fitness observation")
        observations.setdefault(k,[]).append(reward)
    untested=[g for g in candidates if key(g) not in observations]
    if untested:
        choice=untested[0];kind="explore"
    else:
        total=len(history)
        def utility(g):
            v=observations[key(g)]
            return sum(v)/len(v)+.25*math.sqrt(math.log(total+1)/len(v))
        choice=max(candidates,key=utility);kind="exploit"
    return dict(choice),{"kind":kind,"changed":[k for k in DEFAULT if choice[k]!=parent[k]]}

def curriculum(tasks,probes,families,genome,seed,per_family=8):
    genome=validate(genome)
    rng=random.Random(seed)
    selected=[]
    for family in families:
        group=[r for r in tasks if r["family"]==family]
        if len(group)<per_family:raise ValueError("Insufficient curriculum cases")
        rng.shuffle(group)
        def priority(r):
            count,n=probes[r["id"]]
            if type(count) is not int or type(n) is not int or not 0<=count<=n or n<1:
                raise ValueError("Invalid probe evidence")
            rate=count/n
            strategy=genome["strategy"]
            if strategy=="repair":return (rate,)
            if strategy=="hard_failure":return (rate,-r["difficulty"])
            if strategy=="frontier":return (abs(rate-.5),)
            return (0,)
        selected.extend(sorted(group,key=priority)[:per_family])
    return selected

def fitness(gate,confirmation):
    # No accepted update => no positive reward. Confirmation is independently sampled.
    if not gate["passed"]:return min(0.,float(gate["paired"]["delta"]))
    if confirmation is None:raise ValueError("Missing confirmation")
    delta=float(confirmation["paired"]["delta"])
    return max(-1.,min(1.,delta if confirmation["passed"] else min(0.,delta)))
