# Shiftcheck

Compare two releases of a synthetic vehicle API on one machine. Run a healthy control, introduce one reproducible defect, then inspect the contracts and timings that decide the release.

![Latency comparison](evidence/delay.png)

## Start locally

Use a fresh checkout and choose one method. Ports 3000, 8100, 8101 and 8102 should be free. Open http://127.0.0.1:3000 and click **Run comparison**. History starts empty. Select an earlier row to reopen a report and expand a contract for its expected and actual response.

**macOS or Linux** with Python 3.12 as python3, Node 22 and npm

```sh
./start.sh
```

Ctrl+C stops the stack. SQLite keeps runs in runs.db.

**Docker Compose v2** with health check support

```sh
REVISION=$(git rev-parse HEAD) docker compose up --build
# From another terminal, stop with
docker compose down
```

The named history volume survives shutdown. The complete Compose stack was verified on GitHub Actions. The native services, production build, browser flow and CLI were also exercised locally.

## Run the release check

Keep either stack running. Use a separate terminal in the project root. Run benchmarks one at a time on an idle machine. The dashboard enforces one job per control process. External CLI processes are independent.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q --junitxml=reports/contracts.xml
python runner.py healthy
python runner.py field
python runner.py delay --delay 60
python runner.py error
python runner.py timeout
```

Each CLI run replaces reports/MODE.json and reports/MODE.xml. Copy the originals first to retain the supplied evidence. The four fault commands intentionally exit 1. Exit 0 means PASS, 1 means FAIL and 2 means INCONCLUSIVE. JUnit includes both suites and the gate. JSON retains individual requests, timestamps, version labels, source revision where available, policy and system information. The dashboard stores independent reports in SQLite.

## Architecture

```mermaid
flowchart LR
  UI[Next.js dashboard] -->|same origin /api| API[FastAPI control]
  API -->|single background job| R[Python runner]
  API <--> DB[(SQLite)]
  CI[GitHub Actions] --> CLI
  CLI --> R
  R -->|HTTPX| A[Baseline v1]
  R -->|HTTPX| B[Candidate v2]
  CLI --> Files[JSON and JUnit]
```

The control API accepts POST /api/runs?mode=delay&delay=60 and GET /api/runs or /api/runs/{id}. Append ?download=true for a file. Use one Uvicorn worker. On restart unfinished rows become inconclusive. Both fixtures share seeded data and route code. Only the candidate honors scenario headers. Fixed local targets, no redirects, one synchronous request at a time and bounded delays keep the workload controlled. Keep the app local as there is no authentication.

## Reading a verdict

The runner checks readiness, then executes the same 17 cases on each side. A new failure blocks release. A failing baseline contract, any baseline measurement error, missing readiness, runner exception or insufficient data makes the comparison inconclusive. A shared contract failure is marked existing. A green endpoint signal describes performance only.

Each endpoint gets 20 warmups before each block of 100 measured requests. Order is baseline first, candidate first, then baseline first. Across five endpoints that gives **3,000 measured requests** per comparison. The monotonic timer covers HTTP requests including reading the body. Nearest-rank p50 describes typical latency and p95 shows the slow tail. Only successful requests enter percentiles. Each block needs 100 attempts and at least 80 successes. Error rates include every attempt.

* Latency must exceed both a 20% increase and a 20 ms increase in at least two rounds.
* Errors must increase by at least 2 percentage points in at least two rounds. HTTP 500 and timeout scenarios affect every tenth fleet sample including index zero. The contract request uses index zero too.
* Override defaults with --percent, --ms and --points. Use --delay for an injected delay of 1 to 500 ms. The client timeout is 750 ms per network operation.

Warmups reduce cold-start effects. Alternating order and voting reduce sensitivity to a single noisy round. Machine load, OS scheduling and connection reuse still affect results. This is a local comparison without a statistical significance or capacity claim.

## CI and release

The Release workflow builds the full Compose stack, checks the dashboard and SQLite persistence across a control API restart, runs Pytest and the CLI and uploads generated artifacts even on test failure. To reproduce the evidence, run the workflow manually with healthy and field to collect a green and red run. In the default branch ruleset require the **regression** status check before merging. Pull requests run the healthy scenario against the checked-out implementation. Both roles share source, so a shared defect can invalidate the baseline. For independent releases pin the baseline to a known-good image.

See the [case study](CASE-STUDY.md), [screenshots and captioned walkthrough](evidence/) and [measured reports](reports/).
Shiftcheck compares two vehicle API versions across 17 contracts and five endpoints.

The [healthy run](https://github.com/ccgspsps/shiftcheck/actions/runs/50127568483) passed. The [deliberate regression](https://github.com/ccgspsps/shiftcheck/actions/runs/50127578330) failed as expected when two telemetry responses omitted the battery field. Both runs passed 41 Pytest checks and verified report persistence after restarting the Dockerized API.

The release includes both hosted runs’ JSON and JUnit artifacts and a two-minute captioned walkthrough.
