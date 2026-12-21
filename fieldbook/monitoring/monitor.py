"""Case monitoring and the local review inbox."""
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
import asyncio
import json
import logging
import sqlite3
import time
from urllib.parse import urlsplit
from threading import Lock
from typing import Literal

from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from fieldbook.monitoring import pulse
from fieldbook.monitoring import social
from fieldbook.monitoring.briefing import briefing

SCHEMA = """
create table if not exists monitors(
 cid integer primary key references cases(id) on delete cascade,
 config text not null, revision integer not null, due integer,
 checked text, checks text not null default '[]');
create table if not exists headlines(
 id integer primary key autoincrement, cid integer not null references cases(id) on delete cascade,
 fingerprint text not null, data text not null, saved integer references items(id) on delete set null,
 unique(cid,fingerprint));
create index if not exists headline_case on headlines(cid,id);
create table if not exists monitor_review(
 cid integer primary key references cases(id) on delete cascade, last_id integer not null);
create table if not exists monitor_links(
 item integer primary key references items(id) on delete cascade);
"""
MAX_ROWS = 2000

class Plan(BaseModel):
    cid: int = Field(default=0, ge=0)
    name: str = Field(default="", max_length=90)
    terms: str = Field(default="", max_length=240)
    feeds: list[str] = Field(default_factory=list, max_length=len(pulse.FEEDS))
    social: list[str] = Field(default_factory=list,max_length=5)
    topic: str = Field(default="",max_length=90)
    minutes: Literal[0,30,60,360,1440] = 0
    owner: str = Field(default="",max_length=60)
    shift: str = Field(default="",max_length=80)
    revision: int = 0

class Headline(BaseModel):
    title: str = Field(min_length=1,max_length=500)
    url: str = Field(default="", max_length=3000)
    published: str = Field(default="", max_length=60)
    publisher: str = Field(default="Local export", max_length=100)
    platform: str = Field(default="Import", max_length=40)

class Upload(BaseModel):
    rows: list[Headline] = Field(min_length=1,max_length=500)

class Save(BaseModel):
    note: str = Field(default="",max_length=3000)

class Capture(Save):
    fingerprint:str=Field(pattern=r"^[0-9a-f]{64}$")

class Selection(BaseModel):
    ids: list[int] = Field(min_length=1,max_length=MAX_ROWS+500)
    filters: str = Field(default="",max_length=500)

def require_case(db,cid):
    row = db.execute("select name from cases where id=?",(cid,)).fetchone()
    if not row:
        raise HTTPException(404,"Case no longer exists.")
    return row["name"]

def desk_row(item):
    data = json.loads(item["data"])
    title = data.get("title")
    urls = data.get("URLs") or []
    url = next((pulse.link(x) for x in urls if isinstance(x,str) and pulse.link(x)), "") if isinstance(urls,list) else ""
    if not isinstance(title,str) or not pulse.clean(title) or not url or data.get("kind")=="Public headline":
        raise HTTPException(422,"Select evidence with a title and a web source.")
    return dict(id=-item["id"],saved=item["id"],feed="desk",platform="Research desk",
                title=pulse.clean(title)[:500],url=url,publisher=urlsplit(url).hostname.removeprefix("www.")[:100],
                published=pulse.stamp(str(data.get("published",""))),collected=item["created"],volume="")

def inbox(db,cid):
    rows = []
    for x in db.execute("""select h.id,h.data,i.id saved from headlines h
                         left join items i on i.id=h.saved and i.removed is null
                         where h.cid=? order by h.id desc""",(cid,)):
        rows.append(dict(json.loads(x["data"]),id=x["id"],saved=x["saved"]))
    for item in db.execute("""select i.id,i.data,i.created from monitor_links m join items i on i.id=m.item
                            where i.cid=? and i.removed is null order by i.id desc limit 500""",(cid,)):
        rows.append(desk_row(item))
    return rows

def append(db,cid,rows):
    added = 0
    for row in sorted(rows,key=lambda r:r["published"] or r["collected"]):
        fingerprint=pulse.identity(row)
        data=json.dumps(row,ensure_ascii=False)
        inserted=db.execute("insert or ignore into headlines(cid,fingerprint,data) values(?,?,?)",
                            (cid,fingerprint,data)).rowcount
        if not inserted and row.get("external_id"):
            db.execute("update headlines set data=? where cid=? and fingerprint=?",(data,cid,fingerprint))
        added += inserted
    db.execute("""delete from headlines where cid=? and id not in
                  (select id from headlines where cid=? order by id desc limit ?)""",(cid,cid,MAX_ROWS))
    return added

class Monitor:
    def __init__(self,connect,event):
        self.connect, self.event = connect,event
        self.guard = Lock()
        self.active = set()
        self.pool = ThreadPoolExecutor(max_workers=3,thread_name_prefix="case-review")
        with connect() as db:
            db.executescript(SCHEMA)

    def index(self):
        with self.guard:
            running = self.active.copy()
        with self.connect() as db:
            result = []
            for row in db.execute("""select c.id,c.name,m.config,m.revision,m.due,m.checked,m.checks,
                        coalesce(v.last_id,0) last_id,
                        (select count(*) from headlines h where h.cid=c.id and h.id>coalesce(v.last_id,0)) unread,
                        (select count(*) from headlines h where h.cid=c.id) +
                        min(500,(select count(*) from monitor_links l join items i on l.item=i.id
                                where i.cid=c.id and i.removed is null)) total,
                        (select count(*) from items i where i.cid=c.id and i.removed is null) evidence
                        from cases c left join monitors m on m.cid=c.id left join monitor_review v on v.cid=c.id order by c.id desc"""):
                result.append(dict(dict(row), config=json.loads(row["config"] or "null"),
                                   checks=json.loads(row["checks"] or "[]"),running=row["id"] in running))
        return dict(cases=result,networks=social.catalog(),feeds={k:dict(name=v[0],platform=v[1]) for k,v in pulse.FEEDS.items()})

    def plan(self,x:Plan):
        if set(x.feeds)-pulse.FEEDS.keys() or len(set(x.feeds))!=len(x.feeds):
            raise HTTPException(422,"Choose valid, distinct feeds.")
        if not x.feeds and not x.social:
            raise HTTPException(422,"Select a feed or social platform.")
        topic=social.validate(x.social,x.topic) if x.social else ""
        config = x.model_dump(exclude={"cid","name","revision"})
        config["topic"]=topic
        config["terms"] = ", ".join(t.strip() for t in x.terms.split(",") if t.strip())
        if len(config["terms"])>240:
            raise HTTPException(422,"Shorten your topic list.")
        with self.connect() as db:
            db.execute("begin immediate")
            cid = x.cid
            if not cid:
                name = pulse.clean(x.name)
                if not name:
                    raise HTTPException(422,"Enter a case name.")
                try:
                    cid = db.execute("insert into cases(name) values(?)",(name,)).lastrowid
                except sqlite3.IntegrityError:
                    raise HTTPException(409,"That case already exists. Select it from Cases.")
                self.event(db,cid,"case_created")
            require_case(db,cid)
            old = db.execute("select revision from monitors where cid=?",(cid,)).fetchone()
            if (old["revision"] if old else 0)!=x.revision:
                raise HTTPException(409,"This case changed. Reload and try again.")
            due = int(time.time()) + x.minutes*60 if x.minutes else None
            db.execute("""insert into monitors(cid,config,revision,due) values(?,?,1,?)
                        on conflict(cid) do update set config=excluded.config,revision=revision+1,
                        due=excluded.due,checks='[]',checked=null""",(cid,json.dumps(config),due))
            self.event(db,cid,"monitor_configured")
        return dict(cid=cid)

    def start(self,cid:int,scheduled=False):
        with self.guard:
            if cid in self.active:
                return dict(running=True)
            if len(self.active)>=12:
                raise HTTPException(429,"Several cases are queued. Try again shortly.")
            with self.connect() as db:
                row = db.execute("select * from monitors where cid=?",(cid,)).fetchone()
                if not row:
                    raise HTTPException(404,"Set up sources for this case first.")
                if scheduled and (not row["due"] or row["due"]>time.time()):
                    return
            self.active.add(cid)
            self.pool.submit(self._run,cid,dict(row))
        return dict(running=True)

    def _run(self,cid,row):
        try:
            config = json.loads(row["config"])
            try:
                rows, checks = pulse.collect(config["feeds"],config["terms"])
                if config.get("social"):
                    posts,states=social.collect(config["social"],config.get("topic",""),config["terms"])
                    rows.extend(posts)
                    checks.extend(states)
            except Exception:
                logging.exception("Public collection failed")
                rows,checks = [],[dict(key=k,count=0,matched=0,checked=pulse.now(),error="Collection interrupted") for k in config["feeds"]+config.get("social",[])]
            delay = config["minutes"]*60
            with self.connect() as db:
                changed = db.execute("""update monitors set checked=?,checks=?,due=?
                                    where cid=? and revision=?""",
                                    (pulse.now(), json.dumps(checks),int(time.time())+delay if delay else None,
                                     cid,row["revision"])).rowcount
                if changed:
                    added = append(db,cid,rows)
                    self.event(db,cid,"monitor_checked_"+str(added))
        except Exception:
            logging.exception("Could not commit inbox")
        finally:
            with self.guard:
                self.active.discard(cid)

    def tick(self):
        with self.connect() as db:
            ids = [r["cid"] for r in db.execute("select cid from monitors where due<=? order by due limit 12",(int(time.time()),))]
        for cid in ids:
            try:
                self.start(cid,scheduled=True)
            except HTTPException:
                continue

    @asynccontextmanager
    async def lifespan(self,app):
        async def timer():
            while True:
                try:
                    await asyncio.to_thread(self.tick)
                except Exception:
                    logging.exception("Schedule check failed")
                await asyncio.sleep(20)
        task = asyncio.create_task(timer())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
            await asyncio.to_thread(self.pool.shutdown,wait=True)

    def upload(self,cid:int,x:Upload):
        rows = []
        for i, item in enumerate(x.rows,1):
            data = {k:pulse.clean(v) for k,v in item.model_dump().items()}
            if (not data["title"] or (data["url"] and not pulse.link(data["url"]))
                    or (data["published"] and not pulse.stamp(data["published"]))):
                raise HTTPException(422,f"Check the title, link and date in row {i}.")
            data.update(published=pulse.stamp(data["published"]),feed="import",collected=pulse.now(),volume="",
                        platform=data["platform"] or "Import",publisher=data["publisher"] or "Local export")
            rows.append(data)
        with self.connect() as db:
            db.execute("begin immediate")
            require_case(db,cid)
            added = append(db,cid,rows)
            self.event(db,cid,"monitor_imported_"+str(added))
            return dict(added=added)

    def attach(self,cid:int,iid:int):
        with self.connect() as db:
            db.execute("begin immediate")
            item = db.execute("select id,data,created from items where cid=? and id=? and removed is null",(cid,iid)).fetchone()
            if not item:
                raise HTTPException(404,"Active evidence not found in this case.")
            desk_row(item)
            if db.execute("insert or ignore into monitor_links(item) values(?)",(iid,)).rowcount:
                self.event(db,cid,"linked_to_monitor",iid)
        return dict(cid=cid)

    def detach(self,cid:int,iid:int):
        with self.connect() as db:
            if db.execute("""delete from monitor_links where item=? and
                            exists(select 1 from items where id=? and cid=?)""",(iid,iid,cid)).rowcount:
                self.event(db,cid,"unlinked_from_monitor",iid)
        return True

    def capture(self,cid:int,x:Capture):
        entry=social.recent_row(x.fingerprint)
        with self.connect() as db:
            db.execute("begin immediate")
            require_case(db,cid)
            append(db,cid,[entry])
            hid=db.execute("select id from headlines where cid=? and fingerprint=?",(cid,x.fingerprint)).fetchone()["id"]
            return self._save(db,cid,hid,x.note)

    def save(self,cid:int,hid:int,x:Save):
        with self.connect() as db:
            db.execute("begin immediate")
            return self._save(db,cid,hid,x.note)

    def _save(self,db,cid,hid,note):
        row = db.execute("select * from headlines where cid=? and id=?",(cid,hid)).fetchone()
        if not row:
            raise HTTPException(404,"Headline no longer available.")
        if row["saved"] and db.execute("select id from items where id=? and removed is null",(row["saved"],)).fetchone():
            return dict(saved=row["saved"],existing=True)
        data = json.loads(row["data"])
        data.update(kind="Public headline",URLs=[data["url"]] if data["url"] else [],
                    metadata={"Publisher":data["publisher"],"Platform":data["platform"],
                              "Published":data["published"],"Collected":data["collected"]})
        key = db.execute("insert into items(cid,created,source,note,data) values(?,?,?,?,?)",
                         (cid,pulse.now(),data["publisher"],note,json.dumps(data))).lastrowid
        db.execute("update headlines set saved=? where id=?",(key,hid))
        self.event(db,cid,"saved",key)
        return dict(saved=key,existing=False)

    def mark_read(self,cid:int,hid:int):
        with self.connect() as db:
            db.execute("begin immediate")
            if not db.execute("select 1 from headlines where cid=? and id=?",(cid,hid)).fetchone():
                raise HTTPException(409,"The inbox changed. Refresh to update the review.")
            db.execute("""insert into monitor_review(cid,last_id) values(?,?)
                         on conflict(cid) do update set last_id=max(last_id,excluded.last_id)""",(cid,hid))
        return True

    def report(self,cid:int,x:Selection):
        with self.connect() as db:
            name = require_case(db,cid)
            rows = {r["id"]:r for r in inbox(db,cid)}
            m = db.execute("select checked,checks from monitors where cid=?",(cid,)).fetchone()
        if set(x.ids)-rows.keys():
            raise HTTPException(409,"Inbox changed. Reload before exporting.")
        selected = [pulse.annotate(rows[i]) for i in dict.fromkeys(x.ids)]
        pdf = briefing(name,selected,x.filters,m["checked"] if m else None,json.loads(m["checks"]) if m else [])
        return Response(pdf,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="fieldbook-{cid}.pdf"'})

def install(app,connect,event):
    engine = Monitor(connect,event)
    app.router.lifespan_context = engine.lifespan
    social.install(app)
    app.get("/api/monitor")(engine.index)
    app.post("/api/monitor/{cid}/reviewed/{hid}")(engine.mark_read)
    app.post("/api/monitor/plan")(engine.plan)
    app.post("/api/monitor/{cid}/import")(engine.upload)
    app.post("/api/monitor/{cid}/capture")(engine.capture)
    app.post("/api/monitor/{cid}/save/{hid}")(engine.save)
    app.post("/api/monitor/{cid}/attach/{iid}")(engine.attach)
    app.post("/api/monitor/{cid}/detach/{iid}")(engine.detach)
    app.post("/api/monitor/{cid}/report")(engine.report)

    @app.post("/api/monitor/{cid}/run")
    def run(cid:int):
        return engine.start(cid)

    @app.get("/api/monitor/trends")
    def trends():
        rows,checks = pulse.collect(pulse.FEEDS)
        return dict(rows=[pulse.annotate(dict(r,id=i,saved=None)) for i,r in enumerate(rows,1)],checks=checks)

    @app.get("/api/monitor/{cid}/rows")
    def results(cid:int):
        with connect() as db:
            require_case(db,cid)
            rows = inbox(db,cid)
        return [pulse.annotate(r) for r in rows]
    return engine

