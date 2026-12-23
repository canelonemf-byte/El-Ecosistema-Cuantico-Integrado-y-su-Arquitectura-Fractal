"""Pruebas unitarias y de integración para AGs-Core v3/v3.6 y FastAPI Observabilidad."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient as FastAPITestClient

from src.ags_core_bridge.orchestrator_bridge import (
    AGsMemoryRAG,
    MasterRegistry,
    Planner,
    SafetyCircuitBreakers,
)
from src.api.fastapi_orchestrator import CircuitState, GenerateRequest, create_app


def test_ags_safety_circuit_breakers() -> None:
    v_ok = SafetyCircuitBreakers.check_voltage_regulator(2.5)
    assert v_ok.triggered is False and v_ok.applied_value == 2.5

    v_clamp = SafetyCircuitBreakers.check_voltage_regulator(12.0)
    assert v_clamp.triggered is True and v_clamp.applied_value == 3.0

    j_clamp = SafetyCircuitBreakers.check_medical_safety_clamp(0.45)
    assert j_clamp.triggered is True and j_clamp.applied_value == 0.12

    t_clamp = SafetyCircuitBreakers.check_thermal_clamp(220.0)
    assert t_clamp.triggered is True and t_clamp.applied_value == 150.0

    bw_clamp = SafetyCircuitBreakers.check_bandwidth_expansion(1.2, magnetic_saturation=True)
    assert bw_clamp.triggered is True and bw_clamp.applied_value == 5.0


def test_planner_registry_and_sqlite_rag() -> None:
    steps = Planner.decompose("calibrar Bi:YIG; luego evaluar rigidez de Nitinol y luego verificar CymaQuantum 6G")
    assert len(steps) == 3

    assert "biyig_gordon" in MasterRegistry.route(steps[0])
    assert "binary_helix" in MasterRegistry.route(steps[1])
    assert "cymaquantum" in MasterRegistry.route(steps[2])

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_file = Path(tmp_dir) / "ags_memory.sqlite"
        rag = AGsMemoryRAG(db_path=db_file)
        try:
            rag.log_event("calibrar Bi:YIG 1550 nm", "assistant", "Q=1.52e5 viable en cavidad", project="biyig_gordon")
            rag.log_event("rigidez Nitinol 00->11", "assistant", "Delta_K > 400% validado", project="binary_helix")
            rag.log_event("tokamak D-3He", "assistant", "T <= 150 keV clamp activo", project="d3he_tokamak")
            rag.log_event("aurea vortex PZT-5H", "assistant", "18.4 mW/cm^3 a 120 Hz", project="aurea_vortex")

            top3 = rag.retrieve_top_k("Bi:YIG 1550 nm cavidad", top_k=3)
            assert len(top3) == 3
            assert top3[0]["project"] == "biyig_gordon"
        finally:
            rag.close()


def test_fastapi_circuit_breaker_fallback_and_endpoints() -> None:
    calls = {"openai": 0, "anthropic": 0, "ags_lora_local": 0}

    def fake_openai(req: GenerateRequest) -> str:
        calls["openai"] += 1
        raise RuntimeError("OpenAI timeout simulado")

    def fake_anthropic(req: GenerateRequest) -> str:
        calls["anthropic"] += 1
        if calls["anthropic"] == 1:
            raise RuntimeError("Anthropic 503 simulado")
        return f"anthropic_ok:{req.prompt[:16]}"

    def fake_lora(req: GenerateRequest) -> str:
        calls["ags_lora_local"] += 1
        return f"lora_ok:{req.prompt[:16]}"

    with tempfile.TemporaryDirectory() as tmp_dir:
        app = create_app(
            provider_callers={
                "openai": fake_openai,
                "anthropic": fake_anthropic,
                "ags_lora_local": fake_lora,
            },
            failure_threshold=2,
            recovery_timeout_s=0.05,
            api_key_override="test_key_solo_pruebas",
            memory_db_path=str(Path(tmp_dir) / "api_memory.sqlite"),
        )
        try:
            with FastAPITestClient(app) as client:
                # 1. Primera llamada falla en openai y anthropic, cae a ags_lora_local
                r1 = client.post("/v1/generate", json={"prompt": "analiza Bi:YIG", "use_lora_adapter": True})
                assert r1.status_code == 200
                body1 = r1.json()
                assert body1["provider_used"] == "ags_lora_local"
                assert body1["fallback_chain_tried"] == ["openai", "anthropic", "ags_lora_local"]

                # 2. Segunda llamada falla en openai (abre su circuito tras 2 fallos) y responde anthropic
                r2 = client.post("/v1/generate", json={"prompt": "verifica CymaQuantum", "use_lora_adapter": False})
                assert r2.status_code == 200
                assert r2.json()["provider_used"] == "anthropic"

                # 3. Salud y métricas Prometheus
                health = client.get("/health")
                assert health.status_code == 200
                assert health.json()["circuits"]["openai"] == CircuitState.OPEN.name

                metrics_resp = client.get("/metrics")
                assert metrics_resp.status_code == 200
                metrics_txt = metrics_resp.text
                assert "llm_requests_total" in metrics_txt
                assert "llm_fallback_triggered_total" in metrics_txt
                assert "llm_circuit_breaker_state" in metrics_txt

                # 4. Espera recovery_timeout_s -> circuito openai pasa a HALF_OPEN
                time.sleep(0.06)
                health2 = client.get("/health")
                assert health2.json()["circuits"]["openai"] == CircuitState.HALF_OPEN.name

                # 5. Endpoints AGs-Core /api/v1/status y /api/v1/query con X-API-Key
                st = client.get("/api/v1/status")
                assert st.status_code == 200
                assert len(st.json()["safety_clamps"]) == 4

                unauth = client.post("/api/v1/query", json={"query": "balance ecosistema", "plan": True})
                assert unauth.status_code == 401

                ok_q = client.post(
                    "/api/v1/query",
                    headers={"X-API-Key": "test_key_solo_pruebas"},
                    json={"query": "balance ecosistema; luego revisar Aurea Vortex", "plan": True},
                )
                assert ok_q.status_code == 200
                res_q = ok_q.json()["result"]
                assert res_q["ags_gpt_lora_backend"] == "[NO_CONFIRMADO: AGS_LORA_LOCAL_URL]"
                assert len(res_q["steps"]) == 2
        finally:
            app.state.orchestrator.memory.close()
