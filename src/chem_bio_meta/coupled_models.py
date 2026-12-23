"""
[MODELO] / [HIPÓTESIS] Modelos acoplados de transporte, reacción-difusión,
cinética logarítmica, disipación electromagnética, transducción S_log,
respuesta compleja en frecuencia y métrica efectiva de Gordon en Bi:YIG.
"""
import numpy as np

R_GAS_J_MOL_K = 8.314462618   # [HECHO] Constante universal de gases [J/(mol*K)]
C_LIGHT_M_S = 299792458.0     # [HECHO] Velocidad de la luz en el vacío [m/s]
EPSILON_0_F_M = 8.8541878128e-12  # [HECHO] Permitividad del vacío [F/m]


def complex_susceptibility(
    omega_rad_s: np.ndarray, omega_0_rad_s: float,
    alpha_gilbert: float = 1e-5, chi_0: float = 1.0
) -> np.ndarray:
    """
    [MODELO] Susceptibilidad compleja chi(omega) = chi'(omega) + i*chi''(omega) [adimensional].
    La disipación chi'' es proporcional al amortiguamiento de Gilbert alpha.
    """
    gamma = alpha_gilbert * omega_rad_s
    denom = (omega_0_rad_s ** 2 - omega_rad_s ** 2) - 1j * (2.0 * gamma * omega_rad_s)
    return (chi_0 * (omega_0_rad_s ** 2)) / denom


def gordon_effective_index(
    mu_0_h_m: float, delta_mu_h_m: float, omega_floquet_rad_s: float,
    eps_rel: float, t_s: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """
    [HIPÓTESIS] Índice de refracción efectivo n_eff(t) y componente métrica g_rr(t) = -n_eff^2(t).
    """
    mu_eff_rel = (mu_0_h_m + delta_mu_h_m * np.cos(omega_floquet_rad_s * t_s)) / mu_0_h_m
    if np.any(mu_eff_rel <= 0.0):
        raise ValueError("mu_eff debe permanecer estrictamente positiva para métrica hiperbólica real.")
    n_eff = np.sqrt(eps_rel * mu_eff_rel)
    g_rr = -(n_eff ** 2)
    return n_eff, g_rr


def electromagnetic_dissipation_power_density(
    omega_rad_s: float, eps_imag: float, e_loc_v_m: float
) -> float:
    """
    [MODELO] Densidad de potencia disipada por pérdidas dieléctricas/ópticas [W*m^-3]:
    q_em = 0.5 * omega * epsilon_0 * eps''(omega) * E_loc^2.
    """
    if omega_rad_s < 0.0 or eps_imag < 0.0 or e_loc_v_m < 0.0:
        raise ValueError("omega_rad_s, eps_imag y e_loc_v_m deben ser no negativos.")
    return float(0.5 * omega_rad_s * EPSILON_0_F_M * eps_imag * (e_loc_v_m ** 2))


def reaction_diffusion_step_1d(
    conc_mol_m3: np.ndarray, diffusivity_m2_s: float,
    k_r_s_inv: float, dt_s: float, dx_m: float
) -> np.ndarray:
    """
    [MODELO] Un paso explícito de Euler 1D para reacción-difusión con frontera Neumann nula:
    d c_i / dt = D_i * d^2 c_i / dx^2 - k_r * c_i.
    Verifica condición de estabilidad CFL: D_i * dt / dx^2 <= 0.5.
    """
    if diffusivity_m2_s < 0.0 or k_r_s_inv < 0.0 or dt_s <= 0.0 or dx_m <= 0.0:
        raise ValueError("Parámetros físicos y discretización deben ser válidos en SI.")
    cfl = diffusivity_m2_s * dt_s / (dx_m ** 2)
    if cfl > 0.5:
        raise ValueError(f"Inestabilidad numérica CFL={cfl:.3f} > 0.5; reduzca dt_s o aumente dx_m.")
    if conc_mol_m3.ndim != 1 or conc_mol_m3.size < 3:
        raise ValueError("conc_mol_m3 debe ser un vector 1D de longitud >= 3.")

    laplacian = np.zeros_like(conc_mol_m3, dtype=float)
    laplacian[1:-1] = (conc_mol_m3[2:] - 2.0 * conc_mol_m3[1:-1] + conc_mol_m3[:-2]) / (dx_m ** 2)
    laplacian[0] = (conc_mol_m3[1] - conc_mol_m3[0]) / (dx_m ** 2)
    laplacian[-1] = (conc_mol_m3[-2] - conc_mol_m3[-1]) / (dx_m ** 2)

    next_c = conc_mol_m3 + dt_s * (diffusivity_m2_s * laplacian - k_r_s_inv * conc_mol_m3)
    return np.maximum(next_c, 0.0)


def logarithmic_biosensor_transduction(
    c_a_mol_m3: float, c_0_mol_m3: float,
    eps_noise_mol_m3: float, kappa: float = 1.0
) -> float:
    """
    [MODELO] Transducción de biosensado en escala logarítmica [adimensional]:
    S_log = kappa * log10(1 + c_a / (c_0 + eps_ruido)).
    """
    if c_a_mol_m3 < 0.0 or c_0_mol_m3 < 0.0 or eps_noise_mol_m3 < 0.0:
        raise ValueError("Las concentraciones y piso de ruido en [mol*m^-3] deben ser >= 0.")
    denom = c_0_mol_m3 + eps_noise_mol_m3
    if denom <= 0.0:
        raise ValueError("c_0 + eps_ruido debe ser estrictamente positivo.")
    return float(kappa * np.log10(1.0 + c_a_mol_m3 / denom))


def log_reaction_rate(k_0_s_inv: float, delta_g_mag_j_mol: float, temp_k: float) -> float:
    """
    [HIPÓTESIS] Cinética química en escala logarítmica bajo perturbación de barrera delta_G_mag.
    Retorna ln(k_mod) [adimensional] con k_mod en [s^-1].
    """
    if temp_k <= 0.0 or k_0_s_inv <= 0.0:
        raise ValueError("Temperatura y constante basal deben ser positivas en escala SI.")
    return float(np.log(k_0_s_inv) - (delta_g_mag_j_mol / (R_GAS_J_MOL_K * temp_k)))


def snr_db_logarithmic(
    p_signal_w: float, p_thermal_w: float, p_laser_w: float, p_mech_w: float
) -> float:
    """
    [MODELO] Relación señal-ruido en dB para espectroscopía BLS / interferometría.
    """
    noise_total = p_thermal_w + p_laser_w + p_mech_w
    if p_signal_w <= 0.0 or noise_total <= 0.0:
        raise ValueError("Las potencias en [W] deben ser estrictamente positivas.")
    return float(10.0 * np.log10(p_signal_w / noise_total))
