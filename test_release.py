import pytest
import runner
from suite import cases


@pytest.mark.parametrize("case", cases, ids=[c[0] for c in cases])
@pytest.mark.parametrize("i", [0, 1])
def test_contract(i, case):
    with runner.client(i, "healthy", 60) as c:
        result = runner.check(c, case)
        assert result["ok"], result


@pytest.mark.parametrize(
    "p95,errors,count,expected",
    [
        (125, 0, 1, "pass"),
        (125, 0, 2, "latency"),
        (120, 0, 3, "pass"),
        (100, 2, 2, "errors"),
        (100, 21, 3, "insufficient"),
    ],
)
def test_votes(p95, errors, count, expected):
    a = dict(n=100, p95=100, errors=0, success=100)
    b = dict(n=100, p95=p95, errors=errors, success=100 - errors)
    assert (
        runner.compare(
            [(a, b)] * count + [(a, a)] * (3 - count), dict(ms=20, points=2, percent=20)
        )
        == expected
    )


def test_unhealthy(monkeypatch):
    monkeypatch.setattr(runner, "check", lambda *args: {"ok": False})
    monkeypatch.setattr(runner.time, "sleep", lambda _: None)
    assert runner.run()["verdict"] == "INCONCLUSIVE"


def test_timeout():
    with runner.client(1, "timeout", 60) as c:
        assert runner.request(c, "/vehicles")["error"] == "ReadTimeout"
