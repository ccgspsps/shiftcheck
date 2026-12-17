import asyncio, os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI()
fleet = [{"id": 1, "model": "Atlas"}, {"id": 2, "model": "Iris"}]
candidate = os.getenv("ROLE") == "candidate"


@app.middleware("http")
async def inject(request: Request, call_next):
    mode = request.headers.get("scenario") if candidate else None
    if request.url.path == "/vehicles":
        if mode == "delay":
            await asyncio.sleep(
                min(500, max(0, int(request.headers.get("delay", "60")))) / 1000
            )
        if int(request.headers.get("sample", "0")) % 10 == 0:
            if mode == "error":
                return JSONResponse({"detail": "Injected"}, 500)
            if mode == "timeout":
                await asyncio.sleep(1)
    return await call_next(request)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/vehicles")
def vehicles():
    return fleet


@app.get("/vehicles/{id}")
def vehicle(id: int):
    if id not in (1, 2):
        raise HTTPException(404, "Unknown vehicle")
    return fleet[id - 1]


@app.get("/vehicles/{id}/telemetry")
def telemetry(id: int, request: Request):
    vehicle(id)
    result = {"speed": 0, "battery": 80 - id}
    if candidate and request.headers.get("scenario") == "field":
        del result["battery"]
    return result


class Reading(BaseModel):
    battery: int = Field(ge=0, le=100, strict=True)


@app.post("/diagnostics")
def diagnostics(data: Reading):
    return {"charge": data.battery < 20}
