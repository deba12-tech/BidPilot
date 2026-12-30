from agent import *
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import RLock
import argparse, hmac, time, sys, fcntl
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

DATA=Path(os.environ.get("BIDPILOT_DATA",str(ROOT/"data")))
STATE=DATA/"workspace.json"
LOCK=RLock()
TOKEN=os.environ.get("BIDPILOT_TOKEN","")
@contextmanager
def locked():
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with LOCK, open(DATA/"workspace.lock","a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(f,fcntl.LOCK_UN)
def blank(): return {"docs":[],"approvals":{},"report":None,"runs":[],"folder":"","connector":"box","model":"","box_warnings":[]}
def load():
    if not STATE.exists(): return blank()
    return json.loads(STATE.read_text())
def save(s):
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=DATA,delete=False) as f:
        json.dump(s,f,ensure_ascii=False); temp=f.name
    os.chmod(temp,0o600); os.replace(temp,STATE)
def public(s):
    return {**{k:v for k,v in s.items() if k not in ("docs","approvals")}, "docs":[{k:v for k,v in d.items() if k not in ("raw","pages")} for d in s["docs"]]}
def sync(s):
    if not s.get("folder"): raise ValueError("Set a Box folder ID")
    provider=s.get("connector","box")
    if provider not in ("box","github"):raise ValueError("Unsupported source")
    docs,warnings=fetch_github(s["folder"]) if provider=="github" else fetch_box(s["folder"])
    # Never replace a known snapshot on partial read.
    if warnings: raise ValueError("Connector sync incomplete: "+ "; ".join(warnings)[:250])
    old=[d for d in s["docs"] if not d["source"].startswith(("box:","github:"))]
    if len(old)+len(docs)>MAX_DOCS: raise ValueError("Workspace document limit reached")
    if sum(d["role"]=="tender" for d in old+docs)>1: raise ValueError("Keep exactly one tender (tender-*.pdf) per workspace")
    s["docs"]=old+docs;s["box_warnings"]=[]
    if any(d["role"]=="tender" for d in s["docs"]):
        s["model"]=""
        return analyze(s)
    s["report"]=None
    return None
def approve(s,p):
    if not s.get("report"): raise ValueError("Run analysis first")
    row=next((r for r in s["report"]["requirements"] if r["id"]==p.get("id")),None)
    if not row or row["fingerprint"]!=p.get("fingerprint"): raise ValueError("Refresh: evidence changed")
    status=p.get("status"); note=str(p.get("note",""))[:800]; selected=p.get("selected",[])
    if status not in ("confirmed","blocked","review","missing","not_applicable"): raise ValueError("Invalid decision")
    if status in ("confirmed","not_applicable","blocked") and not note.strip(): raise ValueError("Add your reason or review note")
    if not isinstance(selected,list) or not all(isinstance(x,str) and x in {e["sha"] for e in row["evidence"]} for x in selected): raise ValueError("Select only cited candidates")
    if status=="confirmed" and row["evidence"] and not selected: raise ValueError("Select the evidence you actually reviewed")
    s["approvals"][row["id"]]={"fingerprint":row["fingerprint"],"status":status,"note":note,"selected":selected}
    previous=s.get("model","");s["model"]=""
    # Update status and actions directly: owner review must not silently rerun a paid/AI service.
    row["status"]=status;row["note"]=note;row["selected"]=selected
    r=s["report"];r["totals"]=dict(Counter(q["status"] for q in r["requirements"]))
    r["tasks"]=[{"id":q["id"],"title":q["label"],"action":"Resolve blocker" if q["status"]=="blocked" else "Obtain supporting evidence" if q["status"]=="missing" else "Review cited clause and evidence","page":q["page"],"priority":"urgent" if "deadline" in q["categories"] or "emd" in q["categories"] else "normal"} for q in r["requirements"] if q["status"] not in ("confirmed","not_applicable")]
    s["model"]=previous
def put_doc(s,p):
    b=base64.b64decode(p.get("data",""),validate=True)
    doc=make_doc(p["name"],b,p["role"])
    if any(x["sha"]==doc["sha"] and x["role"]==doc["role"] for x in s["docs"]): raise ValueError("Document already present")
    if doc["role"]=="tender": s["docs"]=[d for d in s["docs"] if d["role"]!="tender"];s["approvals"]={}
    if len(s["docs"])>=MAX_DOCS: raise ValueError("Too many documents")
    s["docs"].append(doc);s["report"]=None
class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): pass # no filenames, document text or credentials in access log
    def auth(self): return not TOKEN or hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+TOKEN) or hmac.compare_digest(self.headers.get("Cookie",""),"bidpilot_token="+TOKEN)
    def reply(self,status,body,ctype="application/json",extra=None):
        if isinstance(body,(dict,list)): body=json.dumps(body,ensure_ascii=False).encode()
        if isinstance(body,str):body=body.encode()
        self.send_response(status)
        for k,v in {"Content-Type":ctype,"Content-Length":str(len(body)),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",**(extra or {})}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.path=="/health": return self.reply(200,{"ok":True})
        if not self.auth(): return self.reply(401,{"error":"Workspace authentication required"})
        try:
            with locked():
                if self.path=="/api/state": return self.reply(200,public(load()))
                if self.path=="/api/pack": return self.reply(200,pack(load()),"application/zip",{"Content-Disposition":'attachment; filename="BidPilot-review-pack.zip"'})
            mapping={"/":"index.html","/app.js":"app.js","/styles.css":"styles.css","/favicon.svg":"favicon.svg"}
            if self.path in mapping:
                f=ROOT/"static"/mapping[self.path]
                return self.reply(200,f.read_bytes(),{"html":"text/html; charset=utf-8","js":"text/javascript; charset=utf-8","css":"text/css; charset=utf-8","svg":"image/svg+xml"}[f.suffix[1:]])
            return self.reply(404,{"error":"Not found"})
        except Exception as e: return self.reply(400,{"error":str(e)[:250]})
    def do_POST(self):
        if not self.auth():return self.reply(401,{"error":"Workspace authentication required"})
        if self.headers.get("X-BidPilot")!="1" or self.headers.get("Content-Type","").split(";")[0]!="application/json": return self.reply(403,{"error":"Invalid request origin or format"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<2 or n>14*1024*1024: raise ValueError("Invalid upload size")
            p=json.loads(self.rfile.read(n))
            if not isinstance(p,dict):raise ValueError("Expected object")
            with locked():
                s=load()
                if self.path=="/api/upload": put_doc(s,p)
                elif self.path=="/api/remove":
                    s["docs"]=[d for d in s["docs"] if d["sha"]!=p.get("sha")];s["report"]=None
                elif self.path=="/api/run":
                    model=p.get("model","")
                    if model and model!="openrouter/free": raise ValueError("Only free model route enabled")
                    s["model"]=model;analyze(s);s["model"]=""
                elif self.path=="/api/box":
                    s["connector"]="box";s["folder"]=str(p.get("folder",""));sync(s)
                elif self.path=="/api/github":
                    s["connector"]="github";s["folder"]=str(p.get("folder",""));sync(s)
                elif self.path=="/api/resync":sync(s)
                elif self.path=="/api/review":approve(s,p)
                elif self.path=="/api/deadline":
                    value=str(p.get("deadline",""))
                    if value: datetime.fromisoformat(value)
                    s["deadline"]=value
                elif self.path=="/api/reset":
                    if p.get("confirm")!="DELETE":raise ValueError("Type DELETE to confirm")
                    s=blank()
                else:return self.reply(404,{"error":"Not found"})
                save(s);return self.reply(200,public(s))
        except Exception as e: return self.reply(400,{"error":str(e)[:250]})
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["serve","watch"],nargs="?",default="serve")
    parser.add_argument("--host",default="127.0.0.1");parser.add_argument("--port",type=int,default=8080)
    args=parser.parse_args()
    if args.command=="watch":
        with locked():
            s=load()
            if s.get("folder"):sync(s);save(s);print("Connected workspace refreshed")
            else:print("No connector folder configured")
        return
    ThreadingHTTPServer((args.host,args.port),Handler).serve_forever()
if __name__=="__main__":main()
