"""Servicio FastAPI Multi-Proveedor + Observabilidad + Puente AGs-Core v3 / v3.6.

Basado fielmente en el código verificado de Servicio_FastAPI_AGsGPT_Observabilidad-v2.md
y la interfaz REST de Zenodo_AGs_Core_v3_Complete_Specification.
"""

from __future__ import annotations

import os
import threading
import time
from contextlib import asynccontextmanager
from enum import IntEnum
from typing import Any, Callable, Dict, List, Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

from src.ags_core_bridge.orchestrator_bridge import OrchestratorV3Bridge


class CircuitState(IntEnum):
    CLOSED = 0
    OPEN = 1
    HALF_OPEN = 2


class CircuitBreaker:
    """Circuit breaker thread-safe por proveedor de LLM."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 30.0,
    ) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_s = recovery_timeout_s
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = 0.0
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if (
                self._state == CircuitState.OPEN
                and (time.monotonic() - self._opened_at) >= self.recovery_timeout_s
            ):
                self._state = CircuitState.HALF_OPEN
            return self._state

    def allow_request(self) -> bool:
        return self.state != CircuitState.OPEN

    def record_success(self) -> None:
        with self._lock:
            self._failure_count = 0
            self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        with self._lock:
            self._failure_count += 1
            if self._failure_count >= self.failure_threshold or self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._opened_at = time.monotonic()


class MetricsRegistry:
    """Registro thread-safe compatible con el formato de texto Prometheus 0.0.4."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_total: Dict[tuple, int] = {}
        self.fallbacks_total: Dict[tuple, int] = {}
        self.latency_sum: Dict[str, float] = {}
        self.latency_count: Dict[str, int] = {}

    def inc_request(self, provider: str, status: str) -> None:
        with self._lock:
            key = (provider, status)
            self.requests_total[key] = self.requests_total.get(key, 0) + 1

    def inc_fallback(self, from_provider: str, to_provider: str) -> None:
        with self._lock:
            key = (from_provider, to_provider)
            self.fallbacks_total[key] = self.fallbacks_total.get(key, 0) + 1

    def observe_latency(self, provider: str, seconds: float) -> None:
        with self._lock:
            self.latency_sum[provider] = self.latency_sum.get(provider, 0.0) + seconds
            self.latency_count[provider] = self.latency_count.get(provider, 0) + 1

    def render_prometheus(self, breakers: Dict[str, CircuitBreaker]) -> str:
        lines: List[str] = []
        with self._lock:
            lines.append("# HELP llm_requests_total Total de peticiones procesadas por proveedor y estado.")
            lines.append("# TYPE llm_requests_total counter")
            for (provider, status), val in sorted(self.requests_total.items()):
                lines.append(f'llm_requests_total{{provider="{provider}",status="{status}"}} {val}')

            lines.append("# HELP llm_fallback_triggered_total Total de activaciones de fallback entre proveedores.")
            lines.append("# TYPE llm_fallback_triggered_total counter")
            for (src, dst), val in sorted(self.fallbacks_total.items()):
                lines.append(f'llm_fallback_triggered_total{{from_provider="{src}",to_provider="{dst}"}} {val}')

            lines.append("# HELP llm_request_latency_seconds_sum Suma de latencia de peticiones por proveedor.")
            lines.append("# TYPE llm_request_latency_seconds_sum counter")
            for provider, val in sorted(self.latency_sum.items()):
                lines.append(f'llm_request_latency_seconds_sum{{provider="{provider}"}} {val:.6f}')

            lines.append("# HELP llm_request_latency_seconds_count Conteo de latencia por proveedor.")
            lines.append("# TYPE llm_request_latency_seconds_count counter")
            for provider, val in sorted(self.latency_count.items()):
                lines.append(f'llm_request_latency_seconds_count{{provider="{provider}"}} {val}')

        lines.append("# HELP llm_circuit_breaker_state Estado del circuit breaker (0=CLOSED, 1=OPEN, 2=HALF_OPEN).")
        lines.append("# TYPE llm_circuit_breaker_state gauge")
        for name, cb in sorted(breakers.items()):
            lines.append(f'llm_circuit_breaker_state{{provider="{name}"}} {int(cb.state)}')

        return "\n".join(lines) + "\n"


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=16000)
    max_tokens: int = Field(default=512, ge=1, le=4096)
    temperature: float = Field(default=0.4, ge=0.0, le=2.0)
    use_lora_adapter: bool = Field(default=False)


class GenerateResponse(BaseModel):
    provider_used: str
    content: str
    fallback_chain_tried: List[str]
    latency_ms: float


class AGsQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=8000)
    project: Optional[str] = Field(default=None)
    plan: bool = Field(default=False)


def call_openai(req: GenerateRequest) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY no configurada")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": req.prompt}],
                "max_tokens": req.max_tokens,
                "temperature": req.temperature,
            },
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


def call_anthropic(req: GenerateRequest) -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY no configurada")
    model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            json={
                "model": model,
                "max_tokens": req.max_tokens,
                "temperature": req.temperature,
                "messages": [{"role": "user", "content": req.prompt}],
            },
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]


def call_ags_lora_local(req: GenerateRequest) -> str:
    endpoint = os.getenv("AGS_LORA_LOCAL_URL", "")
    if not endpoint:
        raise RuntimeError("AGS_LORA_LOCAL_URL no configurada")
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(
            endpoint,
            json={"prompt": req.prompt, "max_tokens": req.max_tokens, "temperature": req.temperature},
        )
        resp.raise_for_status()
        return resp.json()["output"]


def create_app(
    provider_callers: Optional[Dict[str, Callable[[GenerateRequest], str]]] = None,
    failure_threshold: int = 3,
    recovery_timeout_s: float = 30.0,
    api_key_override: Optional[str] = None,
    memory_db_path: str = ":memory:",
) -> FastAPI:
    orchestrator = OrchestratorV3Bridge(db_path=memory_db_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            orchestrator.memory.close()

    app = FastAPI(
        title="AGsGPT + LECN-LLP & Quantum-Fractal Orchestrator",
        version="1.3.0",
        lifespan=lifespan,
    )
    app.state.orchestrator = orchestrator
    metrics = MetricsRegistry()
    callers = provider_callers or {
        "openai": call_openai,
        "anthropic": call_anthropic,
        "ags_lora_local": call_ags_lora_local,
    }
    breakers = {
        name: CircuitBreaker(name=name, failure_threshold=failure_threshold, recovery_timeout_s=recovery_timeout_s)
        for name in callers
    }

    @app.get("/health")
    def health() -> Dict[str, Any]:
        states = {name: cb.state.name for name, cb in breakers.items()}
        if all(s == "OPEN" for s in states.values()):
            raise HTTPException(status_code=503, detail={"status": "degraded", "circuits": states})
        return {"status": "ok", "circuits": states}

    @app.get("/metrics")
    def prometheus_metrics() -> Response:
        return Response(
            content=metrics.render_prometheus(breakers),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.post("/v1/generate", response_model=GenerateResponse)
    def generate(req: GenerateRequest) -> GenerateResponse:
        chain = ["openai", "anthropic"]
        if req.use_lora_adapter and "ags_lora_local" in callers:
            chain.append("ags_lora_local")

        tried: List[str] = []
        last_error = "No hay proveedores disponibles"

        for idx, provider in enumerate(chain):
            cb = breakers[provider]
            if not cb.allow_request():
                metrics.inc_request(provider, "circuit_open")
                if idx + 1 < len(chain):
                    metrics.inc_fallback(provider, chain[idx + 1])
                continue

            tried.append(provider)
            t0 = time.perf_counter()
            try:
                content = callers[provider](req)
                dt = time.perf_counter() - t0
                cb.record_success()
                metrics.inc_request(provider, "success")
                metrics.observe_latency(provider, dt)
                return GenerateResponse(
                    provider_used=provider,
                    content=content,
                    fallback_chain_tried=tried,
                    latency_ms=round(dt * 1000.0, 2),
                )
            except Exception as exc:
                dt = time.perf_counter() - t0
                cb.record_failure()
                metrics.inc_request(provider, "error")
                metrics.observe_latency(provider, dt)
                last_error = f"{provider}: {exc}"
                if idx + 1 < len(chain):
                    metrics.inc_fallback(provider, chain[idx + 1])

        raise HTTPException(status_code=503, detail=f"Todos los proveedores fallaron ({last_error})")

    @app.get("/api/v1/status")
    def ags_status() -> Dict[str, Any]:
        return {
            "service": "AGs-Core v3 / Quantum-Fractal Bridge",
            "version": "1.3.0",
            "evidence_level": "[MODELO]",
            "ags_lora_local_configured": bool(os.getenv("AGS_LORA_LOCAL_URL", "")),
            "circuits": {name: cb.state.name for name, cb in breakers.items()},
            "safety_clamps": orchestrator.evaluate_safety(),
        }

    @app.post("/api/v1/query")
    def ags_query(
        req: AGsQueryRequest,
        x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    ) -> Dict[str, Any]:
        expected_key = api_key_override if api_key_override is not None else os.getenv("AGS_CORE_API_KEY", "")
        if expected_key and x_api_key != expected_key:
            raise HTTPException(status_code=401, detail="X-API-Key inválida o ausente")
        return {"result": orchestrator.process_query(req.query, project=req.project, plan=req.plan)}

    return app


app = create_app()
