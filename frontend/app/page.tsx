"use client";
import { useState, useEffect } from "react";
const labels: Record<string, string> = {
  healthy: "Healthy control",
  field: "Missing field",
  delay: "Added latency",
  error: "HTTP 500",
  timeout: "Request timeout",
};
const badge = (s: string) => <span className={s}>{s}</span>;
async function get(url = "", method = "GET") {
  const res = await fetch("/api/runs" + url, { method, cache: "no-store" });
  if (!res.ok)
    throw Error(
      res.status === 409
        ? "Comparison already running"
        : "Could not load run data",
    );
  return res.json();
}
export default function Page() {
  const [list, L] = useState<any[]>([]),
    [id, I] = useState(""),
    [r, R] = useState<any>(),
    [mode, M] = useState("healthy"),
    [error, E] = useState(""),
    [k, K] = useState(0),
    [delay, D] = useState(60),
    [busy, B] = useState(false);
  useEffect(() => {
    let live = true,
      t: any;
    async function refresh() {
      try {
        const rows = await get(),
          key = id || rows[0]?.id;
        const data = key ? await get("/" + key) : null;
        if (live) {
          L(rows);
          R(data);
          E("");
        }
      } catch (e) {
        if (live) E(String(e));
      }
      if (live) t = setTimeout(refresh, 1800);
    }
    refresh();
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [id]);
  async function launch() {
    B(true);
    try {
      const data = await get("?mode=" + mode + "&delay=" + delay, "POST");
      I(data.id);
      R(undefined);
      K(0);
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  return (
    <main>
      <header>
        <b>◩ &nbsp; Shiftcheck</b>
        <small>VEHICLE API &nbsp; / &nbsp; LOCAL</small>
      </header>
      <section>
        <h1>Release comparison</h1>
        <div>Baseline v1 &nbsp; → &nbsp; Candidate v2</div>
        <select
          aria-label="Candidate scenario"
          value={mode}
          onChange={(e) => M(e.target.value)}
        >
          {Object.entries(labels).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
        {mode === "delay" && (
          <label>
            <input
              type="number"
              min="1"
              max="500"
              value={delay}
              onChange={(e) => D(+e.target.value)}
            />{" "}
            ms{" "}
          </label>
        )}
        <button
          disabled={
            busy ||
            list.some((x) => x.verdict === "RUNNING") ||
            delay < 1 ||
            delay > 500
          }
          onClick={launch}
        >
          ▶ &nbsp; Run comparison
        </button>
      </section>
      {error && <p role="alert">{error}</p>}
      <article>
        <aside>
          <h3>Run history</h3>
          {list.map((x) => (
            <button
              key={x.id}
              className={r?.id === x.id ? "active" : ""}
              onClick={() => I(x.id)}
            >
              {labels[x.mode]} {badge(x.verdict)}
              <small>{new Date(x.started).toLocaleString()}</small>
            </button>
          ))}
        </aside>
        <div>
          {r === undefined ? (
            "Loading…"
          ) : !r ? (
            "Choose a candidate and run your first comparison."
          ) : (
            <>
              <h2>
                {labels[r.mode]} {badge(r.verdict)}{" "}
                {r.verdict !== "RUNNING" && (
                  <a href={"/api/runs/" + r.id + "?download=true"}>
                    ↓ JSON report
                  </a>
                )}
              </h2>
              {r.error ||
                (r.verdict === "RUNNING" ? (
                  "Checking contracts and measuring three rounds…"
                ) : (
                  <>
                    <p>
                      {r.tests.filter((x: any) => x.candidate.ok).length} /{" "}
                      {r.tests.length} candidate checks passed ·{" "}
                      {r.tests.filter((x: any) => x.state === "new").length} new
                      failures{" "}
                      {r.mode === "delay" && " · " + r.delay + " ms injected"}
                    </p>
                    <h3>
                      Endpoint performance{" "}
                      <select
                        aria-label="Round"
                        value={k}
                        onChange={(e) => K(+e.target.value)}
                      >
                        {[0, 1, 2].map((i) => (
                          <option key={i} value={i}>
                            Round {i + 1}
                          </option>
                        ))}
                      </select>
                    </h3>
                    <small>
                      Baseline → candidate · milliseconds · verdict across all
                      rounds
                    </small>
                    <table>
                      <thead>
                        <tr>
                          {["Endpoint", "p50", "p95", "Error %", "Signal"].map(
                            (h) => (
                              <th key={h}>{h}</th>
                            ),
                          )}
                        </tr>
                      </thead>
                      <tbody>
                        {r.results.map((x: any) => (
                          <tr key={x.path}>
                            <td>{x.path}</td>
                            {["p50", "p95", "errorPct"].map((f) => (
                              <td key={f}>
                                {x.rounds[k]
                                  .map((y: any) => y[f]?.toFixed(2) ?? "—")
                                  .join(" → ")}
                              </td>
                            ))}
                            <td>{badge(x.result)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <h3>Contract checks</h3>
                    {[...r.tests]
                      .sort(
                        (a, b) =>
                          Number(a.candidate.ok) - Number(b.candidate.ok),
                      )
                      .map((t: any) => (
                        <details key={t.candidate.name}>
                          <summary>
                            {t.candidate.name} {badge(t.state)}
                          </summary>
                          <pre>
                            {JSON.stringify(
                              {
                                expected: t.candidate.expected,
                                baseline: t.baseline.actual,
                                candidate: t.candidate.actual,
                              },
                              null,
                              2,
                            )}
                          </pre>
                        </details>
                      ))}
                  </>
                ))}
            </>
          )}
        </div>
      </article>
    </main>
  );
}
