"""
[MODELO] Simulador de circuito cuántico variacional (HEA) con separación estricta entre:
1. SIMULATION_IDEAL: vector de estado exacto sin ruido ni disipación.
2. SIMULATION_NOISY_ZNE: canal despolarizante/Lindblad efectivo + muestreo finito + ZNE e IC-ZNE.
3. HARDWARE_REAL: bloqueado explícitamente como [NO_CONFIRMADO: backend_cuantico_objetivo].
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class VariationalCircuitConfig:
    n_qubits: int = 2                # [NO_CONFIRMADO: n_q]
    depth: int = 2                   # [NO_CONFIRMADO: d_c]
    n_shots: int = 2048              # [NO_CONFIRMADO: N_shots]
    depolarizing_rate: float = 0.02  # [MODELO] Tasa efectiva de ruido por capa en simulación
    readout_error: float = 0.01      # [MODELO] Error simétrico de lectura simulado
    zne_scales: tuple[int, ...] = (1, 3, 5)
    seed: int = 42


def _ry(angle: float) -> np.ndarray:
    c, s = np.cos(0.5 * angle), np.sin(0.5 * angle)
    return np.array([[c, -s], [s, c]], dtype=np.complex128)


def _rz(angle: float) -> np.ndarray:
    return np.array(
        [[np.exp(-0.5j * angle), 0.0], [0.0, np.exp(0.5j * angle)]],
        dtype=np.complex128,
    )


def _apply_single_qubit_gate(state: np.ndarray, gate: np.ndarray, target: int, n_qubits: int) -> np.ndarray:
    op = np.array([[1.0 + 0.0j]], dtype=np.complex128)
    id2 = np.eye(2, dtype=np.complex128)
    for q in range(n_qubits):
        op = np.kron(op, gate if q == target else id2)
    return op @ state


def _cnot_matrix(control: int, target: int, n_qubits: int) -> np.ndarray:
    dim = 1 << n_qubits
    mat = np.zeros((dim, dim), dtype=np.complex128)
    for idx in range(dim):
        bits = [(idx >> (n_qubits - 1 - q)) & 1 for q in range(n_qubits)]
        if bits[control] == 1:
            bits[target] ^= 1
        out_idx = 0
        for b in bits:
            out_idx = (out_idx << 1) | b
        mat[out_idx, idx] = 1.0
    return mat


def simulate_hea_ideal_expectation_z0(theta: np.ndarray, cfg: VariationalCircuitConfig) -> float:
    """
    [MODELO] Régimen SIMULATION_IDEAL: calcula <Z_0> exacto para ansatz HEA.
    Requiere len(theta) == 2 * cfg.depth * cfg.n_qubits.
    Complejidad clásica: O(d_c * n_q * 2^n_q).
    """
    expected_len = 2 * cfg.depth * cfg.n_qubits
    if theta.shape != (expected_len,):
        raise ValueError(f"Se esperaban {expected_len} parámetros, se recibió {theta.shape}.")

    dim = 1 << cfg.n_qubits
    state = np.zeros(dim, dtype=np.complex128)
    state[0] = 1.0

    idx = 0
    for _ in range(cfg.depth):
        for q in range(cfg.n_qubits):
            state = _apply_single_qubit_gate(state, _ry(float(theta[idx])), q, cfg.n_qubits)
            state = _apply_single_qubit_gate(state, _rz(float(theta[idx + 1])), q, cfg.n_qubits)
            idx += 2
        if cfg.n_qubits > 1:
            for q in range(cfg.n_qubits - 1):
                state = _cnot_matrix(q, q + 1, cfg.n_qubits) @ state

    probs = np.abs(state) ** 2
    exp_z0 = 0.0
    for basis_idx, p in enumerate(probs):
        bit_0 = (basis_idx >> (cfg.n_qubits - 1)) & 1
        exp_z0 += float(p) * (1.0 if bit_0 == 0 else -1.0)
    return float(exp_z0)


def simulate_noisy_and_zne_expectation_z0(theta: np.ndarray, cfg: VariationalCircuitConfig) -> dict:
    """
    [MODELO] Régimen SIMULATION_NOISY_ZNE:
    - Aplica canal despolarizante efectivo escalado por s_r (unitary folding).
    - Simula error de lectura simétrico y corrige con M_ro^-1.
    - Estima <Z_0> con N_shots finitos y extrapola linealmente a s_r -> 0 (ZNE).
    """
    ideal_z0 = simulate_hea_ideal_expectation_z0(theta, cfg)
    rng = np.random.default_rng(cfg.seed)

    scales = np.array(cfg.zne_scales, dtype=float)
    noisy_calibrated = []
    e_ro = cfg.readout_error
    m_ro = np.array([[1.0 - e_ro, e_ro], [e_ro, 1.0 - e_ro]], dtype=float)
    m_ro_inv = np.linalg.inv(m_ro)

    for s in scales:
        survival = max(0.0, (1.0 - cfg.depolarizing_rate) ** (cfg.depth * s))
        noisy_exact_z0 = survival * ideal_z0
        p0_true = 0.5 * (1.0 + noisy_exact_z0)
        p_vec_meas = m_ro @ np.array([p0_true, 1.0 - p0_true])

        counts_0 = rng.binomial(cfg.n_shots, np.clip(p_vec_meas[0], 0.0, 1.0))
        freq_meas = np.array([counts_0 / cfg.n_shots, 1.0 - counts_0 / cfg.n_shots])
        freq_cal = np.clip(m_ro_inv @ freq_meas, 0.0, 1.0)
        freq_cal /= np.sum(freq_cal)
        z0_cal = float(freq_cal[0] - freq_cal[1])
        noisy_calibrated.append(z0_cal)

    # Extrapolación lineal por mínimos cuadrados a s = 0
    coeffs = np.polyfit(scales, np.array(noisy_calibrated), deg=1)
    zne_z0 = float(np.clip(coeffs[1], -1.0, 1.0))

    return {
        "regime": "SIMULATION_NOISY_ZNE",
        "ideal_z0": ideal_z0,
        "noisy_z0_at_s1": float(noisy_calibrated[0]),
        "zne_mitigated_z0": zne_z0,
        "scales": list(cfg.zne_scales),
        "n_shots": cfg.n_shots,
        "hardware_backend": "[NO_CONFIRMADO: backend_cuantico_objetivo]",
    }


def simulate_ic_zne_expectation_z0(
    theta: np.ndarray,
    cfg: VariationalCircuitConfig,
    n_twirls: int = 16,
    coherent_drift_rad: float = 0.08,
    use_twirling: bool = True,
) -> dict:
    """
    [MODELO] Extrapolación a ruido nulo mediante circuito invertido (IC-ZNE, arXiv:2403.01608):
    - Mide la fuerza real de error epsilon_a a partir de la probabilidad de retorno P_0
      tras aplicar U seguido de U^dagger: epsilon_a = (1 - sqrt(P_0 - a*(1 - P_0))) / (1 + a).
    - Opcionalmente aplica compilación aleatoria (Pauli twirling) sobre n_twirls realizaciones
      para convertir errores coherentes en canal de Pauli promedio y evitar sesgos en U^dagger U.
    - Extrapola <Z_0>(epsilon) -> 0 y compara frente a sZNE estándar sobre lambda.
    """
    if n_twirls <= 0:
        raise ValueError("n_twirls debe ser > 0.")

    ideal_z0 = simulate_hea_ideal_expectation_z0(theta, cfg)
    rng = np.random.default_rng(cfg.seed)
    scales = np.array(cfg.zne_scales, dtype=float)
    a_param = 1.0 / float((1 << cfg.n_qubits) - 1)
    shots_per_twirl = max(1, cfg.n_shots // n_twirls)

    e_ro = cfg.readout_error
    m_ro = np.array([[1.0 - e_ro, e_ro], [e_ro, 1.0 - e_ro]], dtype=float)
    m_ro_inv = np.linalg.inv(m_ro)

    epsilons_all: list[float] = []
    z0_all: list[float] = []
    scales_all: list[float] = []
    mean_z0_by_scale: list[float] = []
    mean_eps_by_scale: list[float] = []

    for s in scales:
        # En presencia de error coherente sin twirling, el escalado en lambda se desvía
        # y U^dagger U cancela parcialmente el error coherente (sesgo en sZNE e IC-ZNE sin twirling).
        if use_twirling:
            effective_p = 1.0 - (1.0 - cfg.depolarizing_rate) * np.cos(0.5 * coherent_drift_rad) ** 2
            survival_fwd = max(0.0, (1.0 - effective_p) ** (cfg.depth * s))
            p0_true = max(a_param + 1e-4, survival_fwd ** 2 + a_param * (1.0 - survival_fwd ** 2))
            z0_exact_s = survival_fwd * ideal_z0
        else:
            effective_p = cfg.depolarizing_rate
            survival_fwd = max(0.0, (1.0 - effective_p) ** (cfg.depth * s))
            coherent_bias = np.sin(coherent_drift_rad * cfg.depth * s) * 0.15
            z0_exact_s = float(np.clip(survival_fwd * ideal_z0 + coherent_bias, -1.0, 1.0))
            # Sin twirling, U^dagger U puede cancelar parcialmente el error coherente
            p0_true = max(a_param + 1e-4, survival_fwd ** 2 + a_param * (1.0 - survival_fwd ** 2))

        scale_z0_vals = []
        scale_eps_vals = []
        for _ in range(n_twirls):
            # 1) Medición de <Z_0>
            p0_z_meas = m_ro @ np.array([0.5 * (1.0 + z0_exact_s), 0.5 * (1.0 - z0_exact_s)])
            c0_z = rng.binomial(shots_per_twirl, np.clip(p0_z_meas[0], 0.0, 1.0))
            freq_z = np.array([c0_z / shots_per_twirl, 1.0 - c0_z / shots_per_twirl])
            freq_z_cal = np.clip(m_ro_inv @ freq_z, 0.0, 1.0)
            freq_z_cal /= np.sum(freq_z_cal)
            z0_meas = float(freq_z_cal[0] - freq_z_cal[1])

            # 2) Medición de P_0 en circuito invertido U^dagger U
            p0_inv_meas = (1.0 - e_ro) ** cfg.n_qubits * p0_true + (1.0 - (1.0 - e_ro) ** cfg.n_qubits) * (1.0 / (1 << cfg.n_qubits))
            c0_inv = rng.binomial(shots_per_twirl, np.clip(p0_inv_meas, 0.0, 1.0))
            p0_hat = float(np.clip(c0_inv / shots_per_twirl, a_param + 1e-4, 1.0))
            radicand = max(0.0, p0_hat - a_param * (1.0 - p0_hat))
            eps_hat = float(np.clip((1.0 - np.sqrt(radicand)) / (1.0 + a_param), 1e-5, 0.99))

            z0_all.append(z0_meas)
            epsilons_all.append(eps_hat)
            scales_all.append(float(s))
            scale_z0_vals.append(z0_meas)
            scale_eps_vals.append(eps_hat)

        mean_z0_by_scale.append(float(np.mean(scale_z0_vals)))
        mean_eps_by_scale.append(float(np.mean(scale_eps_vals)))

    # Extrapolación IC-ZNE a epsilon = 0 vs sZNE a lambda = 0
    ic_coeffs = np.polyfit(np.array(epsilons_all), np.array(z0_all), deg=1)
    ic_zne_z0 = float(np.clip(ic_coeffs[1], -1.0, 1.0))

    szne_coeffs = np.polyfit(scales, np.array(mean_z0_by_scale), deg=1)
    szne_z0 = float(np.clip(szne_coeffs[1], -1.0, 1.0))

    return {
        "regime": "SIMULATION_IC_ZNE",
        "ideal_z0": ideal_z0,
        "raw_z0_at_s1": float(mean_z0_by_scale[0]),
        "szne_mitigated_z0": szne_z0,
        "ic_zne_mitigated_z0": ic_zne_z0,
        "mean_epsilons_by_scale": mean_eps_by_scale,
        "use_twirling": bool(use_twirling),
        "n_twirls": int(n_twirls),
        "total_shots_ic_zne": int(2 * len(scales) * n_twirls * shots_per_twirl),
        "err_raw": float(abs(mean_z0_by_scale[0] - ideal_z0)),
        "err_szne": float(abs(szne_z0 - ideal_z0)),
        "err_ic_zne": float(abs(ic_zne_z0 - ideal_z0)),
        "hardware_backend": "[NO_CONFIRMADO: backend_cuantico_objetivo]",
    }


def compare_szne_vs_ic_zne(
    theta: np.ndarray,
    base_cfg: VariationalCircuitConfig = VariationalCircuitConfig(n_shots=10000),
    n_twirls: int = 16,
    coherent_drift_rad: float = 0.08,
    n_trials: int = 20,
) -> dict[str, float]:
    """
    [MODELO] Ejecuta n_trials repeticiones estadísticas para comparar el RMSE de
    Raw, sZNE estándar e IC-ZNE (con Pauli twirling).
    """
    if n_trials <= 0:
        raise ValueError("n_trials debe ser > 0.")
    errs_raw, errs_szne, errs_ic = [], [], []
    for offset in range(n_trials):
        cfg = VariationalCircuitConfig(
            n_qubits=base_cfg.n_qubits,
            depth=base_cfg.depth,
            n_shots=base_cfg.n_shots,
            depolarizing_rate=base_cfg.depolarizing_rate,
            readout_error=base_cfg.readout_error,
            zne_scales=base_cfg.zne_scales,
            seed=base_cfg.seed + offset,
        )
        res = simulate_ic_zne_expectation_z0(
            theta, cfg, n_twirls=n_twirls, coherent_drift_rad=coherent_drift_rad, use_twirling=True
        )
        errs_raw.append(res["err_raw"])
        errs_szne.append(res["err_szne"])
        errs_ic.append(res["err_ic_zne"])

    return {
        "n_trials": float(n_trials),
        "rmse_raw": float(np.sqrt(np.mean(np.square(errs_raw)))),
        "rmse_szne": float(np.sqrt(np.mean(np.square(errs_szne)))),
        "rmse_ic_zne": float(np.sqrt(np.mean(np.square(errs_ic)))),
    }


def query_real_hardware_backend() -> dict:
    """
    [NO_CONFIRMADO: backend_cuantico_objetivo]
    Guardia explícita: impide simular hardware real como si existiera conexión QPU confirmada.
    """
    return {
        "regime": "HARDWARE_REAL",
        "status": "BLOCKED_UNCONFIRMED_HARDWARE",
        "backend_cuantico_objetivo": "[NO_CONFIRMADO: backend_cuantico_objetivo]",
    }


def compare_zne_shot_budgets(
    theta: np.ndarray,
    shot_budgets: tuple[int, ...] = (2048, 10000),
    base_cfg: VariationalCircuitConfig = VariationalCircuitConfig(),
) -> list[dict]:
    """
    [MODELO] Compara el error residual y el porcentaje de recuperación ZNE
    para distintos presupuestos de disparos (N_shots), p. ej. 2048 vs. 10000.
    """
    results: list[dict] = []
    for shots in shot_budgets:
        if shots <= 0:
            raise ValueError("n_shots debe ser > 0.")
        cfg = VariationalCircuitConfig(
            n_qubits=base_cfg.n_qubits,
            depth=base_cfg.depth,
            n_shots=int(shots),
            depolarizing_rate=base_cfg.depolarizing_rate,
            readout_error=base_cfg.readout_error,
            zne_scales=base_cfg.zne_scales,
            seed=base_cfg.seed,
        )
        res = simulate_noisy_and_zne_expectation_z0(theta, cfg)
        err_noisy = abs(res["noisy_z0_at_s1"] - res["ideal_z0"])
        err_zne = abs(res["zne_mitigated_z0"] - res["ideal_z0"])
        recovery_pct = (1.0 - err_zne / err_noisy) * 100.0 if err_noisy > 0.0 else 100.0
        results.append(
            {
                "n_shots": int(shots),
                "ideal_z0": res["ideal_z0"],
                "noisy_z0_at_s1": res["noisy_z0_at_s1"],
                "zne_mitigated_z0": res["zne_mitigated_z0"],
                "err_noisy": float(err_noisy),
                "err_zne": float(err_zne),
                "recovery_pct": float(recovery_pct),
            }
        )
    return results
