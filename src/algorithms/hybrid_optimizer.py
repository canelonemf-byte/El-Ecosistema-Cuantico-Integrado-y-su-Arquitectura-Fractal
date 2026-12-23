"""
[MODELO] Bucle de optimización híbrido clásico-cuántico (simulado) con
regularización logarítmica adimensional, acoplamiento a IC-ZNE (circuito invertido
+ Pauli twirling) y verificación de convergencia frente al régimen ideal.
"""
from __future__ import annotations

import numpy as np
from src.quantum_core.ansatz_hamiltonian import FloquetHamiltonianParams, expectation_cost_metric
from src.quantum_core.variational_zne_simulator import (
    VariationalCircuitConfig,
    simulate_hea_ideal_expectation_z0,
    simulate_ic_zne_expectation_z0,
)


def logarithmic_regularized_loss(
    theta: np.ndarray, params: FloquetHamiltonianParams,
    target_phase_rad: float, lambda_reg: float = 1e-3
) -> float:
    """
    [MODELO] Combina la métrica de coste adimensional con regularización logarítmica
    normalizada mediante (theta / omega_ref_rad_s)^2.
    """
    base_cost = expectation_cost_metric(theta, params, target_phase_rad)
    theta_norm = theta / params.omega_ref_rad_s
    log_reg = lambda_reg * float(np.sum(np.log1p(theta_norm ** 2)))
    return base_cost + log_reg


def optimize_hybrid_loop(
    theta_init: np.ndarray, params: FloquetHamiltonianParams,
    target_phase_rad: float = 1e-4, max_iter: int = 100,
    lr: float = 0.05, tol: float = 1e-8
) -> dict:
    """
    [MODELO] Descenso por gradiente numérico finito en modo simulación clásica.
    Complejidad temporal: O(max_iter * dim(theta)).
    """
    theta = theta_init.astype(float).copy()
    eps = 1e-6 * params.omega_ref_rad_s
    history = []

    for _ in range(max_iter):
        loss = logarithmic_regularized_loss(theta, params, target_phase_rad)
        history.append(loss)
        grad = np.zeros_like(theta)
        for i in range(len(theta)):
            d = np.zeros_like(theta)
            d[i] = eps
            grad[i] = (
                logarithmic_regularized_loss(theta + d, params, target_phase_rad)
                - logarithmic_regularized_loss(theta - d, params, target_phase_rad)
            ) / (2.0 * eps)

        theta_next = theta - (lr * (params.omega_ref_rad_s ** 2)) * grad
        if np.linalg.norm(theta_next - theta) < tol * params.omega_ref_rad_s:
            theta = theta_next
            break
        theta = theta_next

    return {
        "theta_opt": theta,
        "final_loss": float(history[-1]),
        "iterations": len(history),
        "backend": "CLASSICAL_SIMULATION_ONLY",  # [NO_CONFIRMADO: backend_cuantico]
    }


def variational_circuit_loss(
    theta: np.ndarray,
    cfg: VariationalCircuitConfig = VariationalCircuitConfig(),
    target_z0: float = 0.75,
    mitigation_mode: str = "ic_zne",
    n_twirls: int = 16,
    coherent_drift_rad: float = 0.08,
    lambda_reg: float = 1e-3,
) -> tuple[float, float]:
    """
    [MODELO] Evalúa la pérdida variacional (z0_est - target_z0)^2 + regularización logarítmica
    usando el modo elegido ('ideal', 'raw', 'szne', 'ic_zne').
    Devuelve (loss, z0_estimado).
    """
    if mitigation_mode == "ideal":
        z0_est = simulate_hea_ideal_expectation_z0(theta, cfg)
    else:
        res = simulate_ic_zne_expectation_z0(
            theta,
            cfg,
            n_twirls=n_twirls,
            coherent_drift_rad=coherent_drift_rad,
            use_twirling=True,
        )
        if mitigation_mode == "raw":
            z0_est = float(res["raw_z0_at_s1"])
        elif mitigation_mode == "szne":
            z0_est = float(res["szne_mitigated_z0"])
        elif mitigation_mode == "ic_zne":
            z0_est = float(res["ic_zne_mitigated_z0"])
        else:
            raise ValueError(f"mitigation_mode no válido: {mitigation_mode}")

    loss = (z0_est - float(target_z0)) ** 2 + lambda_reg * float(np.sum(np.log1p(theta ** 2)))
    return float(loss), float(z0_est)


def optimize_variational_ic_zne_loop(
    theta_init: np.ndarray,
    cfg: VariationalCircuitConfig = VariationalCircuitConfig(n_shots=10000, seed=42),
    target_z0: float = 0.75,
    mitigation_mode: str = "ic_zne",
    max_iter: int = 15,
    lr: float = 0.35,
    eps: float = 0.06,
    n_twirls: int = 16,
    coherent_drift_rad: float = 0.08,
    lambda_reg: float = 1e-3,
) -> dict:
    """
    [MODELO] Optimiza los ángulos variacionales del circuito HEA usando
    el estimador elegido ('raw', 'szne', 'ic_zne' o 'ideal') y mide la convergencia
    real frente al valor esperado exacto sin ruido (final_z0_ideal).
    """
    theta = np.asarray(theta_init, dtype=float).copy()
    history: list[float] = []

    for _ in range(max_iter):
        loss, _ = variational_circuit_loss(
            theta,
            cfg=cfg,
            target_z0=target_z0,
            mitigation_mode=mitigation_mode,
            n_twirls=n_twirls,
            coherent_drift_rad=coherent_drift_rad,
            lambda_reg=lambda_reg,
        )
        history.append(loss)
        grad = np.zeros_like(theta)
        for i in range(len(theta)):
            d = np.zeros_like(theta)
            d[i] = eps
            loss_p, _ = variational_circuit_loss(
                theta + d, cfg=cfg, target_z0=target_z0,
                mitigation_mode=mitigation_mode, n_twirls=n_twirls,
                coherent_drift_rad=coherent_drift_rad, lambda_reg=lambda_reg,
            )
            loss_m, _ = variational_circuit_loss(
                theta - d, cfg=cfg, target_z0=target_z0,
                mitigation_mode=mitigation_mode, n_twirls=n_twirls,
                coherent_drift_rad=coherent_drift_rad, lambda_reg=lambda_reg,
            )
            grad[i] = (loss_p - loss_m) / (2.0 * eps)

        theta = theta - lr * grad

    final_loss, final_z0_est = variational_circuit_loss(
        theta, cfg=cfg, target_z0=target_z0, mitigation_mode=mitigation_mode,
        n_twirls=n_twirls, coherent_drift_rad=coherent_drift_rad, lambda_reg=lambda_reg,
    )
    final_ideal_loss, final_z0_ideal = variational_circuit_loss(
        theta, cfg=cfg, target_z0=target_z0, mitigation_mode="ideal", lambda_reg=lambda_reg,
    )

    return {
        "mitigation_mode": mitigation_mode,
        "theta_opt": theta,
        "final_loss": float(final_loss),
        "final_z0_est": float(final_z0_est),
        "final_z0_ideal": float(final_z0_ideal),
        "ideal_target_error": float(abs(final_z0_ideal - target_z0)),
        "final_ideal_loss": float(final_ideal_loss),
        "iterations": len(history),
        "history": history,
        "backend": "CLASSICAL_SIMULATION_ONLY",  # [NO_CONFIRMADO: backend_cuantico_objetivo]
    }


def compare_optimizer_mitigation_modes(
    theta_init: np.ndarray,
    cfg: VariationalCircuitConfig = VariationalCircuitConfig(n_shots=10000, seed=42),
    target_z0: float = 0.75,
    max_iter: int = 12,
) -> dict[str, dict]:
    """
    [MODELO] Compara la convergencia del optimizador variacional bajo tres
    regímenes de evaluación: sin mitigar ('raw'), ZNE estándar ('szne') e
    IC-ZNE con Pauli twirling ('ic_zne').
    """
    return {
        mode: optimize_variational_ic_zne_loop(
            theta_init=theta_init,
            cfg=cfg,
            target_z0=target_z0,
            mitigation_mode=mode,
            max_iter=max_iter,
        )
        for mode in ("raw", "szne", "ic_zne")
    }
