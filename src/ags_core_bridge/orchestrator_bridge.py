"""Puente de orquestación AGs-Core v3 / v3.6 integrado con el Ecosistema Cuántico-Fractal.

Implementa únicamente los componentes verificados en las fuentes del proyecto:
- Cortacircuitos físicos de seguridad permanente (mei_rit, neuroglyq, d3he_tokamak, q_matrix).
- Planificador multi-paso (Planner) con descomposición por expresiones regulares.
- Enrutador MasterRegistry (8 sub-agentes AGs-Core + módulos del Ecosistema Fractal).
- Memoria semántica persistente en SQLite (AGsMemoryRAG, tabla events, top_k=3).
"""

from __future__ import annotations

import math
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SafetyClampResult:
    """Resultado de evaluación de un cortacircuito físico permanente."""

    agent: str
    clamp_name: str
    limit_label: str
    requested_value: float
    applied_value: float
    triggered: bool
    unit: str
    action: str


class SafetyCircuitBreakers:
    """Cuatro cortacircuitos físicos de seguridad permanente de AGs-Core v3."""

    VOLTAGE_LIMIT_KV: float = 3.0
    TDCS_CURRENT_DENSITY_LIMIT_MA_CM2: float = 0.12
    PLASMA_TEMP_LIMIT_KEV: float = 150.0
    Q_MATRIX_EXPANSION_BANDWIDTH_MHZ: float = 5.0

    @classmethod
    def check_voltage_regulator(cls, voltage_kv: float) -> SafetyClampResult:
        if not math.isfinite(voltage_kv) or voltage_kv < 0.0:
            raise ValueError("voltage_kv debe ser finito y >= 0")
        triggered = voltage_kv > cls.VOLTAGE_LIMIT_KV
        applied = min(voltage_kv, cls.VOLTAGE_LIMIT_KV)
        return SafetyClampResult(
            agent="mei_rit",
            clamp_name="VOLTAGE REGULATOR",
            limit_label="V <= 3.0 kV",
            requested_value=float(voltage_kv),
            applied_value=float(applied),
            triggered=triggered,
            unit="kV",
            action="Prevención de arco eléctrico catastrófico" if triggered else "Dentro de rango seguro",
        )

    @classmethod
    def check_medical_safety_clamp(cls, current_density_ma_cm2: float) -> SafetyClampResult:
        if not math.isfinite(current_density_ma_cm2) or current_density_ma_cm2 < 0.0:
            raise ValueError("current_density_ma_cm2 debe ser finito y >= 0")
        triggered = current_density_ma_cm2 > cls.TDCS_CURRENT_DENSITY_LIMIT_MA_CM2
        applied = min(current_density_ma_cm2, cls.TDCS_CURRENT_DENSITY_LIMIT_MA_CM2)
        return SafetyClampResult(
            agent="neuroglyq",
            clamp_name="MEDICAL SAFETY CLAMP",
            limit_label="J <= 0.12 mA/cm^2",
            requested_value=float(current_density_ma_cm2),
            applied_value=float(applied),
            triggered=triggered,
            unit="mA/cm^2",
            action="Techo biomédico tDCS aplicado" if triggered else "Dentro de rango biomédico seguro",
        )

    @classmethod
    def check_thermal_clamp(cls, ion_temp_kev: float) -> SafetyClampResult:
        if not math.isfinite(ion_temp_kev) or ion_temp_kev < 0.0:
            raise ValueError("ion_temp_kev debe ser finito y >= 0")
        triggered = ion_temp_kev > cls.PLASMA_TEMP_LIMIT_KEV
        applied = min(ion_temp_kev, cls.PLASMA_TEMP_LIMIT_KEV)
        return SafetyClampResult(
            agent="d3he_tokamak",
            clamp_name="THERMAL CLAMP",
            limit_label="T <= 150.0 keV",
            requested_value=float(ion_temp_kev),
            applied_value=float(applied),
            triggered=triggered,
            unit="keV",
            action="Parada térmica preventiva contra inestabilidades disruptivas" if triggered else "Operación estable",
        )

    @classmethod
    def check_bandwidth_expansion(cls, bandwidth_mhz: float, magnetic_saturation: bool = False) -> SafetyClampResult:
        if not math.isfinite(bandwidth_mhz) or bandwidth_mhz <= 0.0:
            raise ValueError("bandwidth_mhz debe ser finito y > 0")
        triggered = bool(magnetic_saturation)
        applied = max(bandwidth_mhz, cls.Q_MATRIX_EXPANSION_BANDWIDTH_MHZ) if triggered else bandwidth_mhz
        return SafetyClampResult(
            agent="q_matrix",
            clamp_name="BANDWIDTH EXPANSION",
            limit_label="5.0 MHz ante saturación",
            requested_value=float(bandwidth_mhz),
            applied_value=float(applied),
            triggered=triggered,
            unit="MHz",
            action="Ancho de línea expandido a 5.0 MHz por saturación magnética" if triggered else "Ancho de banda nominal",
        )


class MasterRegistry:
    """Enrutador maestro por palabras clave para sub-agentes AGs-Core y módulos fractales."""

    ROUTES: dict[str, tuple[str, ...]] = {
        # 8 sub-agentes físicos de AGs-Core v3
        "zero_a": ("amoniaco", "haber", "bosch", "catalisis", "zero_a"),
        "d3he_tokamak": ("tokamak", "plasma", "fusion", "d-3he", "d3he", "kev"),
        "mei_rit": ("propulsor", "yodo", "voltaje", "mei_rit", "arco"),
        "q_matrix": ("diamante", "nv", "odmr", "zeeman", "q_matrix", "saturacion"),
        "neuroglyq": ("tdcs", "cortical", "neuro", "biosensor", "neuroglyq"),
        "iqm_he3": ("he-3", "he3", "superconductora", "iqm_he3"),
        "ecosistema": ("1000 mw", "balance", "ecosistema", "qaoa"),
        "captura_co2": ("co2", "dac", "captura"),
        # Pilares del Ecosistema Cuántico-Fractal
        "aurea_vortex": ("aurea", "vortex", "fibonacci", "pzt-5h", "piezo"),
        "binary_helix": ("binary", "helix", "nitinol", "rigidez", "ni-ti"),
        "cymaquantum": ("cymaquantum", "purcell", "6g", "soi", "acustico"),
        "fractal_vqe": ("vqe", "metasuperficie", "euv", "ic-zne", "zne", "twolocal"),
        "biyig_gordon": ("biyig", "bi:yig", "gordon", "fabry", "bls", "magnon"),
    }

    @classmethod
    def route(cls, text: str, explicit_project: str | None = None) -> list[str]:
        if explicit_project and explicit_project in cls.ROUTES:
            return [explicit_project]
        low = text.lower()
        matched = [
            agent
            for agent, keywords in cls.ROUTES.items()
            if any(kw in low for kw in keywords)
        ]
        return matched or ["ecosistema"]


class Planner:
    """Descompone objetivos compuestos en lenguaje natural en pasos secuenciales."""

    SPLIT_PATTERN = re.compile(
        r",|;| y luego | entonces | después | además | paso \d+[:.]?",
        flags=re.IGNORECASE,
    )

    @classmethod
    def decompose(cls, goal: str) -> list[str]:
        raw_parts = cls.SPLIT_PATTERN.split(goal.strip())
        steps = [part.strip() for part in raw_parts if part and part.strip()]
        return steps or [goal.strip()]


@dataclass
class AGsMemoryRAG:
    """Memoria persistente SQLite (data/ags_memory.sqlite) con recuperación top_k=3."""

    db_path: str | Path = ":memory:"
    _conn: sqlite3.Connection | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        path_str = str(self.db_path)
        if path_str != ":memory:":
            Path(path_str).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path_str, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                goal TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                project TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def log_event(self, goal: str, role: str, content: str, project: str = "ecosistema") -> int:
        assert self._conn is not None
        ts = datetime.now(timezone.utc).isoformat()
        cur = self._conn.execute(
            "INSERT INTO events (timestamp, goal, role, content, project) VALUES (?, ?, ?, ?, ?)",
            (ts, goal, role, content, project),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def retrieve_top_k(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        assert self._conn is not None
        tokens = set(re.findall(r"[a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ]+", query.lower()))
        rows = self._conn.execute(
            "SELECT id, timestamp, goal, role, content, project FROM events ORDER BY id DESC LIMIT 200"
        ).fetchall()
        scored: list[tuple[int, dict[str, Any]]] = []
        for row_id, ts, goal, role, content, project in rows:
            doc_tokens = set(re.findall(r"[a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ]+", f"{goal} {content} {project}".lower()))
            overlap = len(tokens & doc_tokens)
            scored.append(
                (
                    overlap,
                    {
                        "id": row_id,
                        "timestamp": ts,
                        "goal": goal,
                        "role": role,
                        "content": content,
                        "project": project,
                        "score": overlap,
                    },
                )
            )
        scored.sort(key=lambda item: (item[0], item[1]["id"]), reverse=True)
        return [item[1] for item in scored[:top_k]]


class OrchestratorV3Bridge:
    """Orquestador unificado que enlaza AGs-Core v3 / v3.6 con el Ecosistema Cuántico-Fractal."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.memory = AGsMemoryRAG(db_path=db_path)

    def evaluate_safety(
        self,
        *,
        voltage_kv: float = 1.5,
        current_density_ma_cm2: float = 0.05,
        ion_temp_kev: float = 60.0,
        bandwidth_mhz: float = 1.0,
        magnetic_saturation: bool = False,
    ) -> list[dict[str, Any]]:
        results = [
            SafetyCircuitBreakers.check_voltage_regulator(voltage_kv),
            SafetyCircuitBreakers.check_medical_safety_clamp(current_density_ma_cm2),
            SafetyCircuitBreakers.check_thermal_clamp(ion_temp_kev),
            SafetyCircuitBreakers.check_bandwidth_expansion(bandwidth_mhz, magnetic_saturation=magnetic_saturation),
        ]
        return [
            {
                "agent": r.agent,
                "clamp_name": r.clamp_name,
                "limit": r.limit_label,
                "requested": r.requested_value,
                "applied": r.applied_value,
                "triggered": r.triggered,
                "unit": r.unit,
                "action": r.action,
            }
            for r in results
        ]

    def process_query(
        self,
        query: str,
        *,
        project: str | None = None,
        plan: bool = False,
    ) -> dict[str, Any]:
        steps = Planner.decompose(query) if plan else [query.strip()]
        routed_steps = [
            {"step": step, "agents": MasterRegistry.route(step, explicit_project=project)}
            for step in steps
        ]
        rag_context = self.memory.retrieve_top_k(query, top_k=3)
        primary_agent = routed_steps[0]["agents"][0]
        safety_checks = self.evaluate_safety()
        self.memory.log_event(
            goal=query,
            role="orchestrator",
            content=f"Routed {len(routed_steps)} step(s) -> {primary_agent}",
            project=primary_agent,
        )
        return {
            "evidence_level": "[MODELO]",
            "ags_gpt_lora_backend": "[NO_CONFIRMADO: AGS_LORA_LOCAL_URL]",
            "query": query,
            "plan_enabled": plan,
            "steps": routed_steps,
            "rag_context_count": len(rag_context),
            "rag_context": rag_context,
            "safety_clamps": safety_checks,
        }
