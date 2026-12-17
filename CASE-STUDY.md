# Detecting a slower fleet endpoint

A vehicle API can return the right result while making clients wait longer. I built a local comparison that checks response contracts and latency independently, using synthetic data and real HTTP traffic.

| Candidate | Observed behavior | Gate |
|---|---|---|
| Healthy | All 17 checks passed on each version | PASS |
| Missing field | Two telemetry responses omitted battery despite HTTP 200 | FAIL |
| 60 ms delay | Fleet candidate p95 measured 65.51, 65.21 and 65.18 ms | FAIL |
| HTTP 500 | 10 errors in each 100 fleet requests | FAIL |
| Timeout | 10 read timeouts in each 100 fleet requests | FAIL |

In the delayed run the baseline fleet p95 was 0.47, 0.68 and 0.47 ms. All contracts passed. This showed why a release decision based only on functional tests would miss this defect. The HTTP 500 case showed the complementary problem. Successful requests stayed fast while one in ten attempts failed.

## Engineering log

- Used one fixture implementation with role-specific fault injection to keep data and routes identical. This trades independent release histories for controlled experiments.
- Kept failed samples in the raw report so latency percentiles cannot mask lost requests. Stored complete reports in SQLite to keep exports consistent with the dashboard.
- Switched to standalone Node 22 after the bundled runtime rejected the native Next.js compiler. Verified the production build and launched a healthy run in Chrome. A concurrent request returned 409, invalid mode returned 422 and history matched after restarting FastAPI.
- Verified 41 Pytest cases and local CLI exit codes. The walkthrough includes hosted results. GitHub Actions verified the Docker stack and saved artifacts for both the passing and deliberately failing runs.
