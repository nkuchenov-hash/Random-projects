"""Standalone lifeclub-2026-12 store; no LIFE OS dependencies or credentials."""
import json, os, re, sqlite3, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from copy import deepcopy

ROOT=Path(__file__).parent
DB=os.getenv("LIFECLUB_DB", str(ROOT/"plan.sqlite3"))
SEED=json.loads((ROOT/"seed.json").read_text())
ACTIVITIES=set(SEED["activities"])
FOOD=set(SEED["food"])
DEFAULT=SEED["plan"]
ORIGIN="https://nkuchenov-hash.github.io"
PATH="/api/lifeclub-2026-12"
def connect():
    db=sqlite3.connect(DB, timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS plan(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS history(revision INTEGER PRIMARY KEY, payload TEXT NOT NULL, saved_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("INSERT OR IGNORE INTO plan VALUES(1,0,?)",(json.dumps(DEFAULT),))
    db.execute("INSERT OR IGNORE INTO history(revision,payload) VALUES(0,?)",(json.dumps(DEFAULT),))
    db.commit()
    return db
def get(db):
    n,p=db.execute("SELECT revision,payload FROM plan WHERE id=1").fetchone()
    return {"revision":n,"plan":json.loads(p)}
def valid(p):
    if not isinstance(p,dict) or not {"sat","sun","times"}<=set(p)<={"sat","sun","times","durations"} or not isinstance(p["times"],dict) or set(p["times"])!={"sat","sun"}: return False
    durations=p.get("durations",{})
    if not isinstance(durations,dict) or len(durations)>200 or any(not isinstance(k,str) or not re.fullmatch(r"(?:sat|sun|mon):[a-z0-9:-]{1,70}",k) or type(v)!=int or not 0<=v<=720 or (k=="sat:checkin" and v==0) for k,v in durations.items()):return False
    for d in ("sat","sun"):
        a=p[d]
        if not isinstance(a,list) or len(a)>len(ACTIVITIES):return False
        ids=[]
        for i in a:
            if not isinstance(i,dict) or set(i)!={"id","dur"} or not isinstance(i["id"],str) or i["id"] not in ACTIVITIES or type(i["dur"])!=int or not 15<=i["dur"]<=720:return False
            ids.append(i["id"])
        if len(set(ids))!=len(ids):return False
        if d=="sun" and (sum(k in FOOD for k in ids)>1 or sum(k not in FOOD for k in ids)>1 or "quiz" in ids):return False
        t=p["times"][d]
        if not isinstance(t,dict) or set(t)!={"start","end"} or any(not isinstance(v,str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",v) for v in t.values()):return False
        if d=="sat" and not ("11:30"<=t["start"]<="16:00" and t["end"]=="17:00"):return False
        if d=="sun" and not ("09:00"<=t["start"]<t["end"] and t["end"] in ("14:00","15:00")):return False
    return True
class Conflict(Exception): pass
def scalar(base,current,want):
    if want==base:return current
    if current==base or current==want:return want
    raise Conflict()
def merge_day(base,current,want):
    if want==base:return current
    if current==base or current==want:return want
    b,c,w=({x["id"]:x["dur"] for x in a} for a in (base,current,want))
    merged={}
    for k in set(b)|set(c)|set(w):
        v=scalar(b.get(k),c.get(k),w.get(k))
        if v is not None:merged[k]=v
    # Merge relative-order edits of common surviving items. New, independently
    # inserted items keep their branch order and are inserted near their anchor.
    common=set(b)&set(c)&set(w)&set(merged)
    def order(a,ids):return [x["id"] for x in a if x["id"] in ids]
    bo,co,wo=(order(a,common) for a in (base,current,want))
    chosen=scalar(bo,co,wo)
    primary=want if chosen!=bo and chosen==wo else current
    secondary=current if primary is want else want
    result=order(primary,merged)
    for k in order(secondary,merged):
        if k in result:continue
        seq=order(secondary,merged); i=seq.index(k)
        prev=next((x for x in reversed(seq[:i]) if x in result),None)
        nxt=next((x for x in seq[i+1:] if x in result),None)
        result.insert(result.index(prev)+1 if prev else result.index(nxt) if nxt else len(result),k)
    return [{"id":k,"dur":merged[k]} for k in result]
def merge(base,current,want):
    out=deepcopy(current); conflicts=[]
    for d in ("sat","sun"):
        try:
            if d=="sun":
                def group(p,food):return next((i for i in p["sun"] if (i["id"] in FOOD)==food),None)
                out[d]=[x for f in (False,True) if (x:=scalar(group(base,f),group(current,f),group(want,f))) is not None]
            else:out[d]=merge_day(base[d],current[d],want[d])
        except Conflict:conflicts.append(d)
        for k in ("start","end"):
            try:out["times"][d][k]=scalar(base["times"][d][k],current["times"][d][k],want["times"][d][k])
            except Conflict:conflicts.append("times."+d+"."+k)
    if "durations" in want:
        b,c,w=(p.get("durations",{}) for p in (base,current,want))
        out["durations"]={}
        for k in set(b)|set(c)|set(w):
            try:
                v=scalar(b.get(k),c.get(k),w.get(k))
                if v is not None:out["durations"][k]=v
            except Conflict:conflicts.append("durations."+k)
    if not valid(out): conflicts.append("times")
    return out,conflicts
def update(db,req):
    if not isinstance(req,dict) or set(req)!={"revision","plan"} or type(req["revision"])!=int or not valid(req["plan"]):return 400,{"error":"invalid-plan"}
    db.execute("BEGIN IMMEDIATE")
    latest=get(db)
    saved=db.execute("SELECT payload FROM history WHERE revision=?",(req["revision"],)).fetchone()
    if not saved:
        db.rollback();return 409,{**latest,"conflicts":["revision"]}
    base=json.loads(saved[0]); desired=req["plan"]
    merged,conflicts=merge(base,latest["plan"],desired)
    if conflicts:
        db.rollback();return 409,{**latest,"conflicts":conflicts}
    if merged==latest["plan"]:db.commit();return 200,latest
    revision=latest["revision"]+1
    data=json.dumps(merged,separators=(",",":"))
    db.execute("UPDATE plan SET revision=?,payload=? WHERE id=1",(revision,data))
    db.execute("INSERT INTO history(revision,payload) VALUES(?,?)",(revision,data))
    db.commit()
    return 200,{"revision":revision,"plan":merged}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):pass
    def allowed(self):return self.headers.get("Origin") in (None,ORIGIN,os.getenv("LIFECLUB_TEST_ORIGIN",""))
    def respond(self,status,payload=None):
        data=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else b""
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Lifeclub-Schema","5")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Vary","Origin")
        if self.allowed() and self.headers.get("Origin"):
            self.send_header("Access-Control-Allow-Origin",self.headers["Origin"])
            self.send_header("Access-Control-Allow-Methods","GET, PUT, OPTIONS")
            self.send_header("Access-Control-Allow-Headers","Content-Type")
        self.send_header("Content-Length",str(len(data)));self.end_headers()
        if data:self.wfile.write(data)
    def check(self):
        if urlsplit(self.path).path!=PATH:self.respond(404,{"error":"not-found"});return False
        if not self.allowed():self.respond(403,{"error":"origin"});return False
        return True
    def do_OPTIONS(self):
        if self.check():self.respond(204)
    def do_GET(self):
        if not self.check():return
        with connect() as db:self.respond(200,get(db))
    def do_PUT(self):
        if not self.check():return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=16384 or self.headers.get_content_type()!="application/json":raise ValueError()
            req=json.loads(self.rfile.read(n))
        except (ValueError,UnicodeError):self.respond(400,{"error":"bad-request"});return
        with connect() as db:status,payload=update(db,req)
        self.respond(status,payload)
if __name__=="__main__":
    with connect():pass
    ThreadingHTTPServer(("127.0.0.1",int(os.getenv("LIFECLUB_PORT","18642"))),Handler).serve_forever()
