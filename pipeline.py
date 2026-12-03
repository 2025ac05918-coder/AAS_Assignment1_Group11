"""Deterministic synthetic L&D prototype. No employment decisions."""
import json, sqlite3, hashlib, re, math, time
from pathlib import Path
from datetime import date, timedelta
ROOT = Path(__file__).parent
VERSION = "1.0"
AS_OF = "2026-01-05"
def load(name):
    return json.loads((ROOT / "data" / name).read_text())
def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()
def scrub(s):
    return re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\b\d{10,12}\b", "[REDACTED]", s)
def validate(r):
    errors = []
    required = ("id","track","jd_version","observed_at","available_at","target","current","feedback","hours","source")
    for k in required:
        if k not in r: errors.append("missing:"+k)
    if r.get("jd_version") != 1: errors.append("stale/missing JD")
    if r.get("track") not in ("onboarding","promotion","poc"): errors.append("invalid track")
    h = r.get("hours")
    if not isinstance(h,(int,float)) or not 0 <= h <= 40: errors.append("invalid/missing capacity")
    for key in ("target","current","extra"):
        v=r.get(key,{})
        if not isinstance(v,dict) or any(not isinstance(n,int) or not 0<=n<=5 for n in v.values()): errors.append("invalid:"+key)
    notes=r.get("notes","")
    if not isinstance(notes,str) or scrub(notes)!=notes: errors.append("PII detected")
    fb=r.get("feedback",[])
    if not isinstance(fb,list) or any(not isinstance(f,dict) or not isinstance(f.get("skill"),str) or not isinstance(f.get("score"),int) or not 0<=f["score"]<=5 for f in fb): errors.append("invalid feedback")
    else:
        for skill in {f["skill"] for f in fb}:
            scores=[f["score"] for f in fb if f["skill"]==skill]
            if max(scores)-min(scores)>=3: errors.append("conflicting feedback:"+skill)
    for k in ("observed_at","available_at"):
        try: date.fromisoformat(r[k])
        except (KeyError,ValueError,TypeError): errors.append("invalid:"+k)
    return errors
def features(r, as_of=AS_OF):
    if validate(r): raise ValueError("invalid record")
    if max(r["observed_at"],r["available_at"])>as_of: raise ValueError("future evidence")
    target=dict(r["target"])
    for k,v in r.get("extra",{}).items(): target[k]=max(v,target.get(k,0))
    gaps={k:max(0,v-r["current"].get(k,0)) for k,v in target.items()}
    return {"gaps":gaps,"fitment":1-sum(gaps.values())/max(1,sum(target.values())),
            "feedback_severity":sum(5-f["score"] for f in r["feedback"]),
            "unsaid_delta":sum(max(0,v-r["target"].get(k,0)) for k,v in r.get("extra",{}).items()),
            "promotion_gap":sum(gaps.values()) if r["track"]=="promotion" else 0,
            "stack_delta":sum(gaps.values()) if r["track"]=="poc" else 0,
            "urgency_days":(date.fromisoformat(r["deadline"])-date.fromisoformat(as_of)).days if r.get("deadline") else None,
            "capacity":r["hours"],"as_of":as_of,"version":VERSION,"source_hash":digest(r)}
def select(f,catalog):
    by_id={m["id"]:m for m in catalog}
    done=set(); visiting=set(); ordered=[]
    def visit(mid):
        if mid in done:return
        if mid in visiting:raise ValueError("prerequisite cycle")
        visiting.add(mid)
        m=by_id[mid]
        if m["version"]!=1 or not m.get("rubric"):raise ValueError("stale/missing rubric")
        for p in m["requires"]:visit(p)
        visiting.remove(mid);done.add(mid);ordered.append(m)
    for m in catalog:
        if f["gaps"].get(m["skill"],0)>0:visit(m["id"])
    if set(k for k,v in f["gaps"].items() if v>0)-{m["skill"] for m in ordered}:raise ValueError("catalogue coverage gap")
    return ordered
def schedule(modules,hours,start=AS_OF,overrides=None):
    overrides=overrides or {}
    if not math.isfinite(hours) or hours<=0 or any(not math.isfinite(v) or v<0 for v in overrides.values()):raise ValueError("invalid capacity; human review required")
    week=0; used=0; rows=[]
    for m in modules:
        remaining=m["hours"]; first=None
        while remaining>1e-8:
            capacity=overrides.get(week,hours)
            if week>520:raise ValueError("schedule exceeds horizon")
            free=capacity-used
            if free<=1e-8:week+=1;used=0;continue
            if first is None:first=week
            take=min(free,remaining);remaining-=take;used+=take
        origin=date.fromisoformat(start)
        rows.append({"module":m["id"],"start":str(origin+timedelta(weeks=first)),"end":str(origin+timedelta(weeks=week,days=4)),"evaluation":str(origin+timedelta(weeks=week,days=4)),"task":m["task"],"rubric":m["rubric"],"requires":m["requires"]})
    return rows
def event(modules,hours,before,new_hours=1.5):
    after=schedule(modules,hours,overrides={0:new_hours,1:new_hours})
    return {"version":2,"parent_version":1,"event":{"type":"release_crunch","weeks":2,"hours":new_hours},"status":"draft","timeline":after,"diff":[{"module":a["module"],"old_start":b["start"],"new_start":a["start"],"old_end":b["end"],"new_end":a["end"]} for a,b in zip(after,before) if a!=b]}
def run(out=None):
    out=Path(out or ROOT/"output");out.mkdir(parents=True,exist_ok=True)
    cases=load("cases.json");catalog=load("catalog.json")
    db=sqlite3.connect(out/"pipeline.db")
    db.execute("CREATE TABLE IF NOT EXISTS records(layer TEXT, id TEXT, version TEXT, payload TEXT, PRIMARY KEY(layer,id,version))")
    logs=[];results=[]
    def put(layer,id,version,value):
        db.execute("INSERT OR REPLACE INTO records VALUES (?,?,?,?)",(layer,id,str(version),json.dumps(value,sort_keys=True)))
    def log(id,stage,status,detail=""):
        logs.append({"id":id,"stage":stage,"status":status,"detail":detail})
    def export(name,value):
        (out/name).write_text(json.dumps(value,indent=2))
    export("bronze.json",cases)
    silver=[];quarantine=[]
    for m in catalog:put("document",m["id"],digest(m),m)
    for r in cases:
        id=r.get("id","unknown");t=time.perf_counter()
        log(id,"ingest","ok",digest(r))
        errors=validate(r)
        if errors:
            quarantine.append({"id":id,"errors":errors,"notes":scrub(str(r.get("notes","")))})
            log(id,"quality","quarantine",errors);continue
        silver.append(r);log(id,"quality","pass")
        try:
            f=features(r);put("feature",id,digest(f),f);log(id,"feature","ok")
            mods=select(f,catalog);before=schedule(mods,r["hours"])
            v1={"version":1,"status":"draft","timeline":before,"dataset":digest(r),"catalog":digest(catalog),"rules":VERSION,"features":digest(f)}
            put("plan",id,"1-"+digest(v1),v1);log(id,"plan","ok")
            v2=event(mods,r["hours"],before);v2["parent_hash"]=digest(v1)
            put("plan",id,"2-"+digest(v2),v2);log(id,"schedule_event","ok")
            result={"id":id,"track":r["track"],"features":f,"before":v1,"after":v2,"deadline_risk":bool(r.get("deadline") and v2["timeline"] and v2["timeline"][-1]["end"]>r["deadline"])}
            results.append(result)
            put("warehouse",id,digest(result),{"track":r["track"],"gap":sum(f["gaps"].values()),"modules":len(mods),"changed":len(v2["diff"])})
            log(id,"complete","ok",round((time.perf_counter()-t)*1000,2))
        except (ValueError,KeyError) as e:log(id,"pipeline","failed",str(e))
    db.commit();db.close()
    export("silver.json",silver);export("quarantine.json",quarantine);export("results.json",results);export("audit.json",logs)
    return results,quarantine,logs
if __name__=="__main__":
    results,q,logs=run()
    print(json.dumps({"cases":len(results),"quarantine":q,"audit":logs},indent=2))
