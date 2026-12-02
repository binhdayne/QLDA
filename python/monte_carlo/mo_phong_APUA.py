"""Monte Carlo APUA: 7 duration Beta-PERT, mang 62 task, chi dung Python standard library.
Chay: python mo_phong_APUA.py
Dat APUA_mo_hinh_7_cong_viec.json cung thu muc voi script.
"""
from pathlib import Path
from datetime import datetime,timedelta
import json,csv,math,statistics,time

def betacf(a,b,x):
    qab=a+b;qap=a+1;qam=a-1;c=1.;d=1-qab*x/qap
    if abs(d)<1e-300:d=1e-300
    d=1/d;h=d
    for m in range(1,301):
        m2=2*m;aa=m*(b-m)*x/((qam+m2)*(a+m2));d=1+aa*d
        if abs(d)<1e-300:d=1e-300
        c=1+aa/c
        if abs(c)<1e-300:c=1e-300
        d=1/d;h*=d*c
        aa=-(a+m)*(qab+m)*x/((a+m2)*(qap+m2));d=1+aa*d
        if abs(d)<1e-300:d=1e-300
        c=1+aa/c
        if abs(c)<1e-300:c=1e-300
        d=1/d;v=d*c;h*=v
        if abs(v-1)<3e-14:return h
    raise ArithmeticError('Beta continued fraction did not converge')

def betacdf(x,a,b):
    if x<=0:return 0.
    if x>=1:return 1.
    bt=math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)+a*math.log(x)+b*math.log1p(-x))
    return bt*betacf(a,b,x)/a if x<(a+1)/(a+b+2) else 1-bt*betacf(b,a,1-x)/b

def beta_inverse(p,a,b):
    if p<=0:return 0.
    if p>=1:return 1.
    lo=0.;hi=1.;x=a/(a+b);logb=math.lgamma(a)+math.lgamma(b)-math.lgamma(a+b)
    for k in range(100):
        err=betacdf(x,a,b)-p
        if abs(err)<2e-13:return x
        if err>0:hi=x
        else:lo=x
        density=math.exp((a-1)*math.log(x)+(b-1)*math.log1p(-x)-logb)
        nxt=x-err/density if density else (lo+hi)/2
        x=nxt if lo<nxt<hi else (lo+hi)/2
        if hi-lo<1e-13:return (lo+hi)/2
    raise ArithmeticError('Beta inverse did not converge')

def schedule(tasks,durations,ready):
    state={}
    for t in tasks:
        start=max([t['snet']]+[state[i][1 if kind=='FS' else 0] for i,kind in t['links']])
        if t['id']==34 and ready:start=max(start,state[25][1])
        state[t['id']]=(start,start+durations.get(t['id'],t['duration']))
    return state

def finish_datetime(x,origin):
    day=datetime.fromisoformat(origin).replace(hour=0,minute=0,second=0)
    whole=math.ceil(x)-1;part=x-whole
    while whole:
        day+=timedelta(days=1)
        if day.weekday()<5:whole-=1
    return day+timedelta(hours=8+8*part+(1 if part>.5 else 0))

def percentile(values,q):
    i=(len(values)-1)*q;lo=int(i)
    return values[lo]+(values[min(lo+1,len(values)-1)]-values[lo])*(i-lo)

def main():
    began=time.perf_counter();folder=Path(__file__).resolve().parent
    model=json.loads((folder/'APUA_mo_hinh_7_cong_viec.json').read_text('utf-8'))
    tasks=model['tasks'];risks=model['risk'];n=int(model['runs']);seed=int(model['seed'])
    ready=int(model.get('require_software_ready',1));deadline=model['deadlineCoord'];origin='2021-06-07T08:00:00'
    fixed=schedule(tasks,{i:m for i,a,m,b in risks},ready)
    assert all(max(abs(fixed[t['id']][0]-t['start']),abs(fixed[t['id']][1]-t['finish']))<1e-8 for t in tasks),'Baseline mismatch'
    pars=[]
    for i,a,m,b in risks:
        assert 0<=a<=m<=b,(i,a,m,b)
        pars.append((i,a,m,b,1+4*(m-a)/(b-a) if b>a else 1,1+4*(b-m)/(b-a) if b>a else 1))
    results=[];sample_columns=[[] for _ in risks];unchanged_readiness=0
    with (folder/'APUA_ket_qua_Python.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f);out.writerow(['Lan']+[f'Duration_ID_{i}' for i,a,m,b in risks]+['Finish_workday','Finish_datetime','Delay_workdays','Late'])
        for k in range(n):
            durations={};sample=[]
            for j,(i,a,m,b,alpha,beta) in enumerate(pars):
                seed=(seed*1664525+1013904223)&0xffffffff
                value=a+(b-a)*beta_inverse(seed/2**32,alpha,beta) if b>a else a
                durations[i]=value;sample.append(value);sample_columns[j].append(value)
            state=schedule(tasks,durations,ready);end=state[87][1];results.append(end)
            if abs(schedule(tasks,durations,1-ready)[87][1]-end)<1e-8:unchanged_readiness+=1
            out.writerow([k+1]+sample+[end,finish_datetime(end,origin).isoformat(timespec='seconds'),end-deadline,int(end>deadline)])
            if (k+1)%2000==0:print(f'Calculated {k+1}/{n}',flush=True)
    ordered=sorted(results)
    report={
        'method':'Beta-PERT lambda=4; full 62-task network; FS/SS/SNET; 8h weekdays; no extra holidays; no resource leveling',
        'assumptions':'a/b hypothetical; m initially source duration; seven independent duration draws; other tasks fixed',
        'seed':model['seed'],'runs':n,'require_software_ready':ready,
        'readiness_note':'Optional added condition 25FS -> 34 is confined to simulation; original MPP is unchanged.',
        'baseline_leaf_matches':len(tasks),'baseline_finish':finish_datetime(fixed[87][1],origin).isoformat(timespec='seconds'),
        'probability_on_time':sum(x<=deadline for x in results)/n,
        'late_samples':sum(x>deadline for x in results),'mean_delay_workdays':statistics.mean(results)-deadline,
        'samples_same_finish_when_readiness_toggled':unchanged_readiness,
        'quantiles':{str(q):{'workday':percentile(ordered,q),'datetime':finish_datetime(percentile(ordered,q),origin).isoformat(timespec='seconds')} for q in [.5,.8,.9]},
        'correlations':{str(i):statistics.correlation(sample_columns[j],results) for j,(i,a,m,b) in enumerate(risks)},
        'seconds':time.perf_counter()-began,
    }
    (folder/'APUA_tom_tat_Python.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
