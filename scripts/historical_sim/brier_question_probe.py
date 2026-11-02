#!/usr/bin/env python3
"""Offline PIT probe (D-144): same simple online logistic on the same free series, two questions.
Direction of the next daily change vs "next |change| above the trailing-250 median |change|".
Fit uses only observations before each forecast (online SGD). Evaluation window 2000-2005 (lived span).
Read-only; prints Brier, in-window climatology and Brier skill score. Not wired into the runner."""
import json,math
A='/workspace/invest-agent/data-cache/historical_sim/agg/'
def load(f): return [(r['obs'],r['value']) for r in json.load(open(A+f)) if r['value'] is not None]
def online_logit(X,y,start,lr=0.05,l2=1e-3):
    # PIT: predict t using weights fitted on <t only (SGD, then evaluate)
    w=[0.0]*len(X[0]);ps=[]
    for t in range(len(y)):
        z=sum(a*b for a,b in zip(w,X[t]));p=1/(1+math.exp(-max(-30,min(30,z))))
        if t>=start: ps.append((p,y[t]))
        g=p-y[t]; w=[wi-lr*(g*xi+l2*wi) for wi,xi in zip(w,X[t])]
    return ps
def bs(ps): return sum((p-y)**2 for p,y in ps)/len(ps)
def clim(ps): 
    yb=sum(y for _,y in ps)/len(ps); return yb*(1-yb)
def run(name,ser,lo='2000-01-01',hi='2005-12-31'):
    d=[ser[i][1]-ser[i-1][1] for i in range(1,len(ser))]; dates=[ser[i][0] for i in range(1,len(ser))]
    if name=='eurusd': d=[math.log(ser[i][1]/ser[i-1][1]) for i in range(1,len(ser))]
    Xd=[];yd=[];Xv=[];yv=[];idx=[]
    for t in range(260,len(d)-1):
        past=d[t-250:t+1]; ab=sorted(abs(x) for x in past); med=ab[len(ab)//2]+1e-12
        ew=0
        for x in d[t-60:t+1]: ew=0.94*ew+0.06*x*x
        sd=math.sqrt(ew)+1e-12
        mom5=sum(d[t-4:t+1])/sd; mom20=sum(d[t-19:t+1])/sd
        Xd.append([1,d[t]/sd,mom5/5,mom20/20]); yd.append(1 if d[t+1]>0 else 0)
        Xv.append([1,math.log(sd/med),math.log(abs(d[t])/med+1e-3)/5]); yv.append(1 if abs(d[t+1])>med else 0)
        idx.append(dates[t])
    s=next(i for i,x in enumerate(idx) if x>=lo); e=max(i for i,x in enumerate(idx) if x<=hi)+1
    pd=online_logit(Xd[:e],yd[:e],s); pv=online_logit(Xv[:e],yv[:e],s)
    for lab,ps in (('direction',pd),('vol>median',pv)):
        b=bs(ps);c=clim(ps);print(f"{name:7s} {lab:11s} n={len(ps)} Brier={b:.4f} climatology={c:.4f} BSS={1-b/c:+.4f}")
run('ust10y',load('ust_10y.json')); run('eurusd',load('eurusd.json'))
