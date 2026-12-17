paths = ["/health", "/vehicles", "/vehicles/1", "/vehicles/1/telemetry", "/diagnostics"]
cases = [
    ("Health", paths[0], None, 200, {"ok": True}),
    (
        "Fleet order",
        paths[1],
        None,
        200,
        [{"id": 1, "model": "Atlas"}, {"id": 2, "model": "Iris"}],
    ),
    ("First model", paths[2], None, 200, {"id": 1, "model": "Atlas"}),
    ("Second model", "/vehicles/2", None, 200, {"id": 2, "model": "Iris"}),
    ("Unknown ID", "/vehicles/7", None, 404, {"detail": "Unknown vehicle"}),
    ("Malformed ID", "/vehicles/x", None, 422, None),
    ("Sensor fields", paths[3], None, 200, {"speed": 0, "battery": 79}),
    ("Second battery", "/vehicles/2/telemetry", None, 200, {"speed": 0, "battery": 78}),
    (
        "Unknown telemetry",
        "/vehicles/7/telemetry",
        None,
        404,
        {"detail": "Unknown vehicle"},
    ),
    *[
        (f"Charge at {v}", paths[4], {"battery": v}, 200, {"charge": v < 20})
        for v in (0, 19, 20, 100)
    ],
    *[(f"Reject {v}", paths[4], {"battery": v}, 422, None) for v in (-1, 101, "20")],
    ("Missing reading", paths[4], {}, 422, None),
]


def matches(actual, expected):
    if type(actual) != type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(
            matches(actual[k], v) for k, v in expected.items()
        )
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            matches(a, b) for a, b in zip(actual, expected)
        )
    return actual == expected
