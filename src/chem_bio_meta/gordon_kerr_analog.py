"""
[HECHO]/[MODELO] Análogo gravitacional de la métrica de Gordon para Kerr en
rotación lenta (aproximación perturbativa de Lense-Thirring) acoplado a cavidad Bi:YIG.

Fuente base [HECHO]:
- Liberati, S., Tricella, G., & Visser, M. (2018), "Towards a Gordon form of the
  Kerr spacetime", arXiv:1803.03933v1, Ec. (10), (12) y (13):
  ds^2 = g_bar_{mu nu} dx^mu dx^nu + (1 - c_*^2) (V_mu dx^mu)^2,
  con V_t = -sqrt(1 + 2*m_tilde/r), V_r = sqrt(2*m_tilde/r), V_theta = 0,
  V_phi = 2*m_tilde*a_tilde*sin^2(theta) / (r * sqrt(1 + 2*m_tilde/r)),
  donde ||V||^2 = -1 + O(a_tilde^2) y R_{ab} = O(a_tilde^2).
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from src.chem_bio_meta.cavity_phase_sweep import (
    LAMBDA_PROBE_M,
    FabryPerotSweepConfig,
    fabry_perot_phase_shift_rad,
)


@dataclass(frozen=True)
class GordonLenseThirringConfig:
    m_tilde: float = 0.05                 # [MODELO] Parámetro adimensional de masa efectiva
    a_tilde: float = 0.02                 # [MODELO] Parámetro adimensional de rotación lenta (|a_tilde| << 1)
    eps_rel: float = 15.0                 # [NO_CONFIRMADO: \varepsilon_r]
    finesse: float = 1000.0               # [HECHO] Finura F > 1000
    cavity_length_m: float = 50e-6        # [HECHO] L_cav in [10 um, 100 um]
    lambda_probe_m: float = LAMBDA_PROBE_M


def flat_spherical_background_metric(r: float, theta: float) -> tuple[np.ndarray, np.ndarray]:
    """
    [HECHO] Métrica plana de fondo en coordenadas esféricas (t, r, theta, phi):
    g_bar = diag(-1, 1, r^2, r^2 * sin^2(theta)).
    """
    if r <= 0.0:
        raise ValueError("El radio efectivo r debe ser > 0.")
    sin_th = float(np.sin(theta))
    if abs(sin_th) < 1e-12:
        raise ValueError("sin(theta) debe ser distinto de cero para evitar singularidad coordenada.")
    g_bar = np.diag([-1.0, 1.0, r ** 2, (r * sin_th) ** 2])
    g_bar_inv = np.diag([-1.0, 1.0, 1.0 / (r ** 2), 1.0 / ((r * sin_th) ** 2)])
    return g_bar, g_bar_inv


def lense_thirring_gordon_four_velocity(
    r: float,
    theta: float,
    m_tilde: float,
    a_tilde: float,
) -> np.ndarray:
    """
    [HECHO] 1-forma 4-velocidad V_mu de Liberati-Tricella-Visser (Ec. 10)
    para la aproximación de Lense-Thirring en rotación lenta.
    """
    if r <= 0.0 or m_tilde < 0.0:
        raise ValueError("r debe ser > 0 y m_tilde >= 0.")
    factor = np.sqrt(1.0 + (2.0 * m_tilde) / r)
    v_t = -factor
    v_r = np.sqrt((2.0 * m_tilde) / r)
    v_theta = 0.0
    v_phi = (2.0 * m_tilde * a_tilde * (np.sin(theta) ** 2)) / (r * factor)
    return np.array([v_t, v_r, v_theta, v_phi], dtype=float)


def gordon_lense_thirring_metric(
    r: float,
    theta: float,
    m_tilde: float = 0.05,
    a_tilde: float = 0.02,
    c_star: float = 1.0 / np.sqrt(15.0),
) -> dict[str, np.ndarray | float | bool | str]:
    """
    [HECHO]/[MODELO] Construye la métrica covariante g_{mu nu} y contravariante g^{mu nu}
    en forma de Gordon para rotación lenta (Ec. 10, 12 y 13):
      g_{mu nu} = g_bar_{mu nu} + (1 - c_*^2) V_mu V_nu = g_bar_{mu nu} + v_mu v_nu.
    """
    if not (0.0 < c_star < 1.0):
        raise ValueError("c_star = 1/n_eff debe estar en (0, 1) para un medio dieléctrico pasivo.")

    g_bar, g_bar_inv = flat_spherical_background_metric(r, theta)
    v_unit = lense_thirring_gordon_four_velocity(r, theta, m_tilde, a_tilde)
    v_norm_sq = float(v_unit @ g_bar_inv @ v_unit)

    # 1-forma no normalizada v_mu = sqrt(1 - c_*^2) V_mu (Ec. 12)
    alpha = np.sqrt(1.0 - c_star ** 2)
    v_unnorm = alpha * v_unit
    g_cov = g_bar + np.outer(v_unnorm, v_unnorm)

    # Métrica inversa exacta por fórmula de Sherman-Morrison / Ec. (13)
    v_up = g_bar_inv @ v_unnorm
    denom = 1.0 + float(v_unnorm @ v_up)
    if abs(denom) < 1e-15:
        raise ValueError("Denominador singular en la inversión exacta de Gordon (Ec. 13).")
    g_inv = g_bar_inv - np.outer(v_up, v_up) / denom

    eigvals = np.linalg.eigvalsh(g_cov)
    lorentzian_ok = bool(np.sum(eigvals < 0.0) == 1 and np.sum(eigvals > 0.0) == 3)

    return {
        "g_cov": g_cov,
        "g_inv": g_inv,
        "v_unit": v_unit,
        "v_norm_sq": v_norm_sq,
        "norm_deviation_o_a2": abs(v_norm_sq + 1.0),
        "frame_dragging_gtphi": float(g_cov[0, 3]),
        "eigenvalues": eigvals,
        "lorentzian_signature": lorentzian_ok,
        "ricci_flat_order": "O(a_tilde^2)",
    }


def biyig_cavity_gordon_coupling(
    delta_mu_ratio: float,
    r: float = 2.5,
    theta: float = 0.5 * np.pi,
    cfg: GordonLenseThirringConfig = GordonLenseThirringConfig(),
) -> dict[str, float | bool | np.ndarray | str]:
    """
    [MODELO] Acopla la modulación efectiva de Bi:YIG (n_eff = sqrt(eps_rel * (1 + delta_mu/mu_0)))
    con el análogo óptico de Lense-Thirring en forma de Gordon y el desplazamiento de fase
    en la cavidad Fabry-Pérot.
    """
    if delta_mu_ratio < 0.0:
        raise ValueError("delta_mu_ratio debe ser >= 0.")

    n_eff_0 = float(np.sqrt(cfg.eps_rel))
    n_eff_mod = float(np.sqrt(cfg.eps_rel * (1.0 + delta_mu_ratio)))
    c_star_0 = 1.0 / n_eff_0
    c_star_mod = 1.0 / n_eff_mod

    metric_0 = gordon_lense_thirring_metric(r, theta, cfg.m_tilde, cfg.a_tilde, c_star_0)
    metric_mod = gordon_lense_thirring_metric(r, theta, cfg.m_tilde, cfg.a_tilde, c_star_mod)

    fp_cfg = FabryPerotSweepConfig(
        finesse=cfg.finesse,
        lambda_probe_m=cfg.lambda_probe_m,
        eps_rel=cfg.eps_rel,
    )
    delta_phi_rad = float(fabry_perot_phase_shift_rad(delta_mu_ratio, cfg.cavity_length_m, fp_cfg))

    return {
        "n_eff_0": n_eff_0,
        "n_eff_mod": n_eff_mod,
        "c_star_0": c_star_0,
        "c_star_mod": c_star_mod,
        "delta_c_star": c_star_mod - c_star_0,
        "gtphi_0": float(metric_0["frame_dragging_gtphi"]),
        "gtphi_mod": float(metric_mod["frame_dragging_gtphi"]),
        "delta_gtphi": float(metric_mod["frame_dragging_gtphi"]) - float(metric_0["frame_dragging_gtphi"]),
        "cavity_phase_shift_rad": delta_phi_rad,
        "lorentzian_signature": bool(metric_mod["lorentzian_signature"]),
        "evidence_level": "[HECHO]/[MODELO] Analogo optico (no gravedad real)",
    }
