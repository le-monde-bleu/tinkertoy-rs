"""Unit boundaries are fixed before evaluating the new downstream provider."""
import csv, sys
from pathlib import Path
sys.path.insert(0,"tools/r31")
import model31

roots=dict(model31.BASE,capacity="2",wire="Tagged",port="arm",revision="1",interface="1",toolchain="current",channel_bug="no",control_bug="no")
graph={**model31.NODES,"buffer":["storage","capacity"],"device":["fifo","wire","channel_bug"],"image":["port"]}
graph["pool"]=["buffer"]
graph["issue"]=["control","revision","control_bug"]
targets={**model31.UNITS,"channel":"device","frame":"image"}
units=list(targets)
cases=list(csv.DictReader(Path("tools/r35/changes.csv").read_text().splitlines()))

def closure(key,path=()):
    if key in path:raise ValueError(key)
    if key in roots:return {key}
    if key not in graph or not graph[key]:raise ValueError(key)
    return set().union(*(closure(p,path+(key,)) for p in graph[key]))

deps={k:closure(v) for k,v in targets.items()}

def variant(case,row):
    d=dict(roots,control=case)
    for op in row["change"].split("+"):
        if op=="-":continue
        if op.startswith("-"):del d[op[1:]]
        else:
            k,v=op.split("=")
            d[k]=v
    return d

def manual(row):
    m=row["manual"]
    return units if m=="*" else [] if m=="-" else m.split("+")

def select(a,b,edges=deps):
    if any(set(d)!=set(roots) or not all(d.values()) for d in (a,b)):return units
    changed={k for k in roots if a[k]!=b[k]}
    if changed & {"toolchain","interface","app"}:return units
    return [u for u in units if changed & edges[u]]
