"""Exercise the dashboard proxy and verify SQLite persistence across API restart."""

import subprocess
import time

import httpx


def wait_for(client, path, done):
    for _ in range(90):
        try:
            response = client.get(path)
            if response.is_success and done(response):
                return response
        except httpx.TransportError:
            pass
        time.sleep(1)
    raise TimeoutError(f"Stack did not become ready at {path}")


def verify(restart=True):
    with httpx.Client(
        base_url="http://127.0.0.1:3000", trust_env=False, timeout=5
    ) as client:
        wait_for(client, "/", lambda r: "Shiftcheck" in r.text)
        wait_for(client, "/api/runs", lambda r: isinstance(r.json(), list))
        response = client.post("/api/runs?mode=healthy")
        response.raise_for_status()
        path = "/api/runs/" + response.json()["id"]
        report = wait_for(
            client, path, lambda r: r.json()["verdict"] != "RUNNING"
        ).json()
        if report["verdict"] != "PASS":
            raise RuntimeError(f"Dashboard comparison returned {report['verdict']}")
        if restart:
            subprocess.run(["docker", "compose", "restart", "control"], check=True)
        saved = wait_for(client, path + "?download=true", lambda r: r.json() == report)
        print("Verified dashboard run and JSON download", saved.json()["id"])


if __name__ == "__main__":
    verify()
