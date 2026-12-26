"""Authenticated RISE browser application and stateless JSON API."""
from __future__ import annotations

import hmac
import json
import math
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import StaticFiles

from rise_simulator import (
    ENGINE_VERSION,
    MAX_SCENARIO_BYTES,
    ScenarioValidationError,
    compare_scenarios,
    parse_scenario,
    simulate,
)

APP_VERSION = "1.5.0"
ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
EXAMPLES_DIR = ROOT / "examples"
DEFAULT_DISRUPTION_THRESHOLD = 0.999999
TOKEN_MIN_LENGTH = 32

app = FastAPI(title="RISE Operations Console", version=APP_VERSION,
              docs_url=None, redoc_url=None, openapi_url=None)
bearer = HTTPBearer(auto_error=False)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScenarioCommand(StrictModel):
    scenario: dict[str, Any]
    disruption_threshold: float | None = Field(
        default=None, gt=0.0, le=1.0, allow_inf_nan=False
    )


class ComparisonCommand(StrictModel):
    baseline: dict[str, Any]
    scenario: dict[str, Any]
    disruption_threshold: float | None = Field(
        default=None, gt=0.0, le=1.0, allow_inf_nan=False
    )


class RequestBodyLimitMiddleware:
    """Reject oversized write requests before application JSON parsing."""

    def __init__(self, application, maximum_bytes: int) -> None:
        self.application = application
        self.maximum_bytes = maximum_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.application(scope, receive, send)
            return

        content_length = next(
            (value.decode("latin-1") for key, value in scope.get("headers", [])
             if key.lower() == b"content-length"),
            None,
        )
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                response = JSONResponse({"detail": "Invalid Content-Length header."}, status_code=400)
                await response(scope, receive, send)
                return
            if declared_length < 0 or declared_length > self.maximum_bytes:
                response = JSONResponse(
                    {"detail": f"Request body exceeds {self.maximum_bytes} bytes."},
                    status_code=413,
                )
                await response(scope, receive, send)
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > self.maximum_bytes:
                response = JSONResponse(
                    {"detail": f"Request body exceeds {self.maximum_bytes} bytes."},
                    status_code=413,
                )
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        delivered = False

        async def replay_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.application(scope, replay_receive, send)


app.add_middleware(RequestBodyLimitMiddleware, maximum_bytes=MAX_SCENARIO_BYTES)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def configured_threshold() -> float:
    raw = os.getenv("RISE_DISRUPTION_THRESHOLD", str(DEFAULT_DISRUPTION_THRESHOLD))
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError) as exc:
        raise HTTPException(
            status_code=503, detail="RISE_DISRUPTION_THRESHOLD must be a finite number in (0, 1]."
        ) from exc
    if not math.isfinite(value) or not 0.0 < value <= 1.0:
        raise HTTPException(
            status_code=503, detail="RISE_DISRUPTION_THRESHOLD must be a finite number in (0, 1]."
        )
    return value


async def require_operator(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    expected = os.getenv("RISE_API_TOKEN", "")
    if len(expected) < TOKEN_MIN_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Server access token is not configured (minimum {TOKEN_MIN_LENGTH} characters).",
        )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A bearer access token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not hmac.compare_digest(credentials.credentials.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return "operator"


def builtin_scenarios() -> dict[str, tuple[Path, dict[str, Any]]]:
    """Return built-in examples keyed by their validated scenario ID."""
    scenarios: dict[str, tuple[Path, dict[str, Any]]] = {}
    for path in sorted(EXAMPLES_DIR.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        parsed = parse_scenario(raw)
        if parsed.id in scenarios:
            raise RuntimeError(f"Duplicate built-in scenario identifier: {parsed.id}")
        scenarios[parsed.id] = (path, raw)
    return scenarios


@app.exception_handler(ScenarioValidationError)
async def scenario_validation_handler(request: Request, exc: ScenarioValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": "scenario_validation", "detail": str(exc)},
    )


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/healthz")
async def health() -> dict[str, str]:
    """Unauthenticated liveness probe; reveals no scenario or secret data."""
    return {"status": "ok", "app_version": APP_VERSION, "engine_version": ENGINE_VERSION}


@app.get("/readyz")
async def readiness() -> JSONResponse:
    token_ready = len(os.getenv("RISE_API_TOKEN", "")) >= TOKEN_MIN_LENGTH
    try:
        default_threshold = configured_threshold()
        scenario_count = len(builtin_scenarios())
        examples_ready = scenario_count > 0
    except (OSError, ValueError, json.JSONDecodeError, ScenarioValidationError, HTTPException):
        default_threshold = None
        scenario_count = 0
        examples_ready = False
    ready = token_ready and examples_ready and default_threshold is not None
    payload = {
        "status": "ready" if ready else "not_ready",
        "app_version": APP_VERSION,
        "engine_version": ENGINE_VERSION,
        "builtin_scenario_count": scenario_count,
        "access_token_configured": token_ready,
    }
    return JSONResponse(payload, status_code=200 if ready else 503)


@app.get("/api/config", dependencies=[Depends(require_operator)])
async def config() -> dict[str, Any]:
    return {
        "app_version": APP_VERSION,
        "engine_version": ENGINE_VERSION,
        "default_disruption_threshold": configured_threshold(),
        "max_scenario_bytes": MAX_SCENARIO_BYTES,
        "token_min_length": TOKEN_MIN_LENGTH,
    }


@app.get("/api/scenarios", dependencies=[Depends(require_operator)])
async def list_scenarios() -> dict[str, Any]:
    items = []
    for scenario_id, (_, raw) in builtin_scenarios().items():
        scenario = parse_scenario(raw)
        items.append({
            "id": scenario_id,
            "name": scenario.name,
            "description": scenario.description,
            "horizon_days": scenario.horizon_days,
            "node_count": len(scenario.nodes),
            "dependency_count": len(scenario.dependencies),
            "event_count": len(scenario.events),
        })
    return {"items": items}


@app.get("/api/scenarios/{scenario_id}", dependencies=[Depends(require_operator)])
async def get_scenario(scenario_id: str) -> dict[str, Any]:
    match = builtin_scenarios().get(scenario_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Built-in scenario not found.")
    return {"scenario": match[1]}


@app.post("/api/scenarios/validate", dependencies=[Depends(require_operator)])
async def validate_scenario(command: ScenarioCommand) -> dict[str, Any]:
    scenario = parse_scenario(command.scenario)
    return {
        "valid": True,
        "scenario": {
            "id": scenario.id,
            "name": scenario.name,
            "horizon_days": scenario.horizon_days,
            "node_count": len(scenario.nodes),
            "dependency_count": len(scenario.dependencies),
            "event_count": len(scenario.events),
            "dependency_order": list(scenario.topological_order),
        },
    }


@app.post("/api/simulations", dependencies=[Depends(require_operator)])
async def run_simulation(command: ScenarioCommand) -> dict[str, Any]:
    scenario = parse_scenario(command.scenario)
    threshold = (
        command.disruption_threshold
        if command.disruption_threshold is not None
        else configured_threshold()
    )
    return await run_in_threadpool(simulate, scenario, disruption_threshold=threshold)


@app.post("/api/comparisons", dependencies=[Depends(require_operator)])
async def run_comparison(command: ComparisonCommand) -> dict[str, Any]:
    baseline = parse_scenario(command.baseline)
    scenario = parse_scenario(command.scenario)
    threshold = (
        command.disruption_threshold
        if command.disruption_threshold is not None
        else configured_threshold()
    )
    return await run_in_threadpool(
        compare_scenarios,
        baseline,
        scenario,
        disruption_threshold=threshold,
    )


app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
