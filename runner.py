import argparse, json, os, platform, time, uuid, math, subprocess
from datetime import datetime, timezone
from pathlib import Path
from contextlib import ExitStack
from xml.etree import ElementTree as ET
import httpx
from suite import cases, paths, matches

modes = ["healthy", "field", "delay", "error", "timeout"]
versions = ["baseline", "candidate"]
urls = (
    ["http://baseline:8000", "http://candidate:8000"]
    if os.getenv("STACK")
    else ["http://127.0.0.1:8101", "http://127.0.0.1:8102"]
)


def client(i, mode, delay):
    return httpx.Client(
        base_url=urls[i],
        trust_env=False,
        timeout=0.75,
        headers={"scenario": mode if i else "healthy", "delay": str(delay)},
    )


def request(c, path, data=None, index=0, contract=False):
    start = time.perf_counter()
    status = body = error = None
    try:
        r = c.request(
            "POST" if data is not None else "GET",
            path,
            json=data,
            headers={"sample": str(index)},
        )
        status = r.status_code
        if not r.is_success:
            error = f"HTTP {status}"
        if contract:
            body = r.json()
    except (httpx.HTTPError, ValueError) as e:
        error = type(e).__name__
    result = dict(
        ms=round((time.perf_counter() - start) * 1000, 4), status=status, error=error
    )
    if contract:
        result["body"] = body
    return result


def check(c, case):
    name, path, data, status, expected = case
    a = request(c, path, data, contract=True)
    ok = a["status"] == status and (
        matches(a["body"], expected)
        if expected is not None
        else isinstance(a["body"], dict) and isinstance(a["body"].get("detail"), list)
    )
    return dict(
        name=name,
        path=path,
        input=data,
        expected=[status, expected if expected is not None else "detail array"],
        actual=a,
        ok=ok,
    )


def metrics(samples):
    good = sorted(s["ms"] for s in samples if not s["error"])

    def percentile(p):
        return good[math.ceil(len(good) * p) - 1] if good else None

    return dict(
        n=len(samples),
        success=len(good),
        p50=percentile(0.5),
        p95=percentile(0.95),
        errors=len(samples) - len(good),
        errorPct=100 * (len(samples) - len(good)) / max(1, len(samples)),
        samples=samples,
    )


def compare(rounds, policy):
    slow = errors = 0
    for a, b in rounds:
        if min(a["success"], b["success"]) < 80 or a["n"] != 100 or b["n"] != 100:
            return "insufficient"
        slow += (
            b["p95"] > a["p95"] * (1 + policy["percent"] / 100)
            and b["p95"] - a["p95"] > policy["ms"]
        )
        errors += b["errors"] - a["errors"] >= policy["points"]
    return (
        ", ".join(
            reason for reason, n in [("latency", slow), ("errors", errors)] if n >= 2
        )
        or "pass"
    )


def now():
    return datetime.now(timezone.utc).isoformat()


def run(mode="healthy", delay=60, uid=None, percent=20, ms=20, points=2):
    policy = dict(percent=percent, ms=ms, points=points)
    r = dict(
        id=uid or uuid.uuid4().hex,
        started=now(),
        mode=mode,
        delay=delay,
        policy=policy,
        versions=["fixture-v1", "fixture-v2-" + mode],
        environment=[
            platform.system(),
            platform.release(),
            platform.machine(),
            platform.python_version(),
        ],
        revision=os.getenv("REVISION", "local"),
        verdict="INCONCLUSIVE",
        tests=[],
        results=[],
    )
    try:
        if r["revision"] == "local":
            try:
                r["revision"] = subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
                ).strip()
            except (OSError, subprocess.CalledProcessError):
                pass
        with ExitStack() as stack:
            clients = [stack.enter_context(client(i, mode, delay)) for i in range(2)]
            for c in clients:
                for _ in range(20):
                    if check(c, cases[0])["ok"]:
                        break
                    time.sleep(0.25)
                else:
                    raise RuntimeError("Readiness failed for " + str(c.base_url))
            for case in cases:
                a, b = [check(c, case) for c in clients]
                r["tests"].append(
                    dict(
                        baseline=a,
                        candidate=b,
                        state=("pass" if b["ok"] else "new")
                        if a["ok"]
                        else ("fixed" if b["ok"] else "existing"),
                    )
                )
            invalid = any(not t["baseline"]["ok"] for t in r["tests"])
            failed = any(t["state"] == "new" for t in r["tests"])
            for path in paths:
                rounds = []
                for k in range(3):
                    pair = [None, None]
                    for i in [1, 0] if k == 1 else [0, 1]:

                        def hit(j):
                            return request(
                                clients[i],
                                path,
                                {"battery": 20} if path == paths[-1] else None,
                                j,
                            )

                        for j in range(20):
                            hit(j)
                        pair[i] = metrics([hit(j) for j in range(100)])
                    rounds.append(pair)
                result = compare(rounds, policy)
                invalid |= result == "insufficient" or any(
                    a["errors"] for a, b in rounds
                )
                failed |= result != "pass"
                r["results"].append(dict(path=path, rounds=rounds, result=result))
            if not invalid:
                r["verdict"] = "FAIL" if failed else "PASS"
    except Exception as e:
        r["error"] = str(e)
    r["finished"] = now()
    return r


def save(r):
    path = Path("reports") / r["mode"]
    path.parent.mkdir(exist_ok=True)
    path.with_suffix(".json").write_text(json.dumps(r))
    suite = ET.Element("testsuite", name=r["mode"])
    for t in r["tests"]:
        for v in versions:
            item = ET.SubElement(
                suite,
                "testcase",
                classname=v,
                name=t[v]["name"],
                time=str(t[v]["actual"]["ms"] / 1000),
            )
            if not t[v]["ok"]:
                ET.SubElement(item, "failure").text = json.dumps(t[v])
    gate = ET.SubElement(suite, "testcase", name="Release gate")
    if r["verdict"] != "PASS":
        ET.SubElement(gate, "failure", message=r["verdict"]).text = r.get(
            "error"
        ) or str([(x["path"], x["result"]) for x in r["results"]])
    suite.set("tests", str(len(suite)))
    suite.set("failures", str(len(suite.findall(".//failure"))))
    ET.ElementTree(suite).write(path.with_suffix(".xml"))
    print(
        r["mode"],
        r["verdict"],
        r.get("error", ""),
        [(x["path"], x["result"]) for x in r["results"] if x["result"] != "pass"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=modes)
    for name, default in [("delay", 60), ("percent", 20), ("ms", 20), ("points", 2)]:
        parser.add_argument(
            "--" + name, type=int, default=default, choices=range(1, 501), metavar="N"
        )
    report = run(**vars(parser.parse_args()))
    save(report)
    raise SystemExit({"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}[report["verdict"]])
