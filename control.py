import json, sqlite3, os, uuid, threading
from contextlib import contextmanager
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import Response
from runner import run, modes, now

app = FastAPI()
lock = threading.Lock()


@contextmanager
def db():
    c = sqlite3.connect(os.getenv("DB", "runs.db"))
    try:
        with c:
            yield c
    finally:
        c.close()


def store(r):
    with db() as c:
        c.execute(
            "replace into runs values(?,?,?,?,?)",
            (r["id"], r["started"], r["mode"], r["verdict"], json.dumps(r)),
        )


with db() as c:
    c.execute(
        "create table if not exists runs(id text primary key,started text,mode text,verdict text,data text)"
    )
    c.execute(
        """update runs set verdict='INCONCLUSIVE',data=json_set(data,'$.verdict','INCONCLUSIVE','$.error','Interrupted by restart') where verdict='RUNNING'"""
    )


def worker(mode, delay, uid):
    try:
        store(run(mode, delay, uid))
    finally:
        lock.release()


@app.post("/api/runs", status_code=202)
def start(mode: str, tasks: BackgroundTasks, delay: int = 60):
    if mode not in modes or not 1 <= delay <= 500:
        raise HTTPException(422, "Invalid scenario or delay")
    if not lock.acquire(False):
        raise HTTPException(409, "Comparison in progress")
    uid = uuid.uuid4().hex
    try:
        store(dict(id=uid, started=now(), mode=mode, verdict="RUNNING"))
    except Exception:
        lock.release()
        raise
    tasks.add_task(worker, mode, delay, uid)
    return {"id": uid}


@app.get("/api/runs")
def history():
    with db() as c:
        c.row_factory = sqlite3.Row
        return [
            dict(row)
            for row in c.execute(
                "select id,started,mode,verdict from runs order by started desc"
            )
        ]


@app.get("/api/runs/{uid}")
def detail(uid: str, download: bool = False):
    with db() as c:
        row = c.execute("select data from runs where id=?", (uid,)).fetchone()
        if not row:
            raise HTTPException(404)
        return Response(
            row[0],
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{uid}.json"'}
            if download
            else {},
        )
