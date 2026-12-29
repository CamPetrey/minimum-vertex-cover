"""Subprocess worker used by run_experiments.py.

This file is course infrastructure. It isolates student code so the parent can
apply a wall-clock timeout to each algorithm or bound invocation.
"""
from __future__ import annotations
import argparse, json, math, sys, time, traceback
from argparse import Namespace
from pathlib import Path


def _mvc_validate(graph, solution):
    try:
        vertices=solution["vertices"]; size=solution["size"]
        if not isinstance(vertices,list) or not all(isinstance(v,int) for v in vertices): return False,None,"vertices must be a list of ints"
        if len(vertices)!=len(set(vertices)) or size!=len(vertices): return False,None,"size/vertices mismatch or duplicate vertex"
        s=set(vertices)
        if any(v<0 or v>=graph.num_vertices for v in s): return False,None,"out-of-range vertex"
        if not all(u in s or v in s for u,v in graph.edges): return False,None,"returned set is not a vertex cover"
        return True,size,None
    except Exception as exc: return False,None,str(exc)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--repo-root',required=True); ap.add_argument('--problem',required=True); ap.add_argument('--instance',required=True)
    ap.add_argument('--mode',choices=['solver','bound'],required=True); ap.add_argument('--algorithm'); ap.add_argument('--seed',type=int)
    ap.add_argument('--time-budget',type=float)
    a=ap.parse_args()
    if a.time_budget is not None and (not math.isfinite(a.time_budget) or a.time_budget <= 0):
        ap.error('--time-budget must be finite and positive')
    root=Path(a.repo_root).resolve(); sys.path.insert(0,str(root/'src'))
    try:
        from course.problems import get_problem
        problem=get_problem(a.problem)
        instance=problem.read_instance(a.instance, Namespace(seed=a.seed,time_budget=a.time_budget))
        start=time.perf_counter()
        if a.mode=='bound':
            value=problem.get_bound()(instance); elapsed=time.perf_counter()-start
            if not isinstance(value,(int,float)) or isinstance(value,bool): raise TypeError('bound must return int or float')
            payload={'status':'OK','bound_value':value,'wall_time':elapsed}
        else:
            solver=problem.get_solver(a.algorithm); solution,statistics=solver(instance,Namespace(seed=a.seed,time_budget=a.time_budget)); elapsed=time.perf_counter()-start
            valid,obj,msg=_mvc_validate(instance,solution)
            payload={'status':'OK','solution':solution,'statistics':statistics,'valid':valid,'objective':obj,'validation_message':msg,'wall_time':elapsed}
        print(json.dumps(payload,separators=(',',':')))
    except Exception as exc:
        print(json.dumps({'status':'ERROR','error':f'{type(exc).__name__}: {exc}','traceback':traceback.format_exc(limit=5)}))
        return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
