"""Training Data Generator — synthetic NAND block lifecycle simulation for PRISM-FW.

Generates realistic wear trajectories with labeled failures for ML model training.
"""
from __future__ import annotations
import os
import sys
import math
import numpy as np
import pandas as pd

# Ensure project root is importable
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


def zone_stress_propagation(
    records: list[dict],
    zone_factor: float = 0.15,
    zone_radius: int = 16,
) -> list[dict]:
    """Apply spatial zone stress propagation to training records.

    When a block's wear ratio (S1_ECR) exceeds 0.60, neighboring blocks
    (within ±zone_radius block IDs) have their degradation accelerated
    by zone_factor (15%). This models real NAND zone-correlated failures
    from shared word-lines and read disturb.
    """
    # Build lookup of latest ECR per block
    block_ecr: dict[int, float] = {}
    for r in records:
        block_ecr[r['block_id']] = r.get('S1_ECR', 0)

    stressed_blocks: set[int] = set()
    for bid, ecr in block_ecr.items():
        if ecr > 0.60:
            for neighbor in range(bid - zone_radius, bid + zone_radius):
                if neighbor != bid and neighbor >= 0:
                    stressed_blocks.add(neighbor)

    # Apply stress acceleration to relevant records
    for r in records:
        if r['block_id'] in stressed_blocks:
            r['S2_ECD'] = min(100, r.get('S2_ECD', 0) * (1 + zone_factor))
            r['S6_TSS'] = min(5000, r.get('S6_TSS', 0) * (1 + zone_factor))
            r['S7_WLG'] = min(0.5, r.get('S7_WLG', 0) * (1 + zone_factor * 2))

    return records


def generate_training_data(
    n_lifecycles: int = 4000,
    output_dir: str = None,
    seed: int = 42,
    horizon_H: int = 2000,
    sample_interval: int = 50,
) -> str:
    """Generate synthetic training data for PRISM-FW models.

    Simulates n_lifecycles block lifecycles with randomized parameters.
    Samples feature vectors every sample_interval PE cycles.
    Labels: failure=1 if block reaches UBER within next H erase cycles.

    Args:
        n_lifecycles: Number of block lifecycles to simulate
        output_dir: Output directory for CSV file
        seed: Random seed
        horizon_H: Prediction horizon in erase cycles
        sample_interval: How often to sample features (in PE cycles)

    Returns:
        Path to generated CSV file
    """
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, 'training_data.csv')

    rng = np.random.RandomState(seed)
    records = []

    print(f"Generating {n_lifecycles} block lifecycles...")

    for block_idx in range(n_lifecycles):
        if block_idx % 500 == 0:
            print(f"  Block {block_idx}/{n_lifecycles}...")

        # Randomize block parameters
        beta_true = rng.uniform(0.8, 3.5)
        rated_pe = int(rng.uniform(2000, 5000))

        # Thermal profile: 50% office, 30% datacenter, 20% hot
        temp_roll = rng.random()
        if temp_roll < 0.5:
            base_temp = 25.0
        elif temp_roll < 0.8:
            base_temp = 45.0
        else:
            base_temp = 65.0

        # Read-disturb intensity — correlated with temperature
        read_disturb_base = 10 ** rng.uniform(-1, 0.7)
        read_disturb_intensity = read_disturb_base * (1.0 + 0.02 * max(0, base_temp - 40))

        # Manufacturing defect: 7% early fail (higher to add more early-fail diversity)
        is_defective = rng.random() < 0.07
        if is_defective:
            beta_true = rng.uniform(0.3, 0.7)
            fail_point = int(rated_pe * rng.uniform(0.1, 0.35))
        else:
            # Weibull characteristic life — with per-block variation
            eta_char = rated_pe * rng.uniform(0.55, 0.75)
            fail_point = int(eta_char * (-math.log(rng.uniform(0.001, 0.999))) ** (1.0 / beta_true))
            fail_point = max(rated_pe // 5, min(rated_pe * 2, fail_point))

        # BER/Vref variation
        ber_multiplier = rng.uniform(0.8, 1.5)
        vref_multiplier = rng.uniform(0.7, 2.0)
        if base_temp > 55:
            vref_multiplier *= 1.3

        # Simulate lifecycle
        pe_count = 0
        read_count = 0
        ecc_cumulative = 0
        thermal_stress = 0.0
        prog_times = []

        # Track online beta estimate (simple moving window)
        f_fused_history = []
        beta_est = 1.0
        slope_est = 0.0

        while pe_count < rated_pe:
            pe_count += 1
            ecr = pe_count / rated_pe
            wear_ratio = pe_count / rated_pe

            # Simulate reads between erases
            n_reads = int(rng.poisson(5 * read_disturb_intensity))
            read_count += n_reads

            # BER model — with thermal coupling, proximity-to-failure acceleration
            base_ber = 1e-8
            wear_factor = ecr ** 1.8
            disturb_factor = (read_count / 50000) ** 1.2

            # Expected BER for a normal block at this wear level
            expected_ber = base_ber * (1 + 150 * wear_factor + 30 * disturb_factor)

            # Proximity-to-failure acceleration: BER spikes as block approaches fail_point
            proximity = max(0, 1.0 - (fail_point - pe_count) / max(1, fail_point))  # 0→1 from start→failure
            if proximity > 0.7:
                # Near-failure BER spike (exponential blowup in last 30% of life)
                failure_boost = 1.0 + 5.0 * ((proximity - 0.7) / 0.3) ** 2
            else:
                failure_boost = 1.0

            thermal_ber_boost = 1.0 + 0.5 * max(0, (base_temp - 55) / 30)
            ber = expected_ber * ber_multiplier * thermal_ber_boost * failure_boost
            page_bits = 131072
            ecc_errors = max(0, int(rng.poisson(ber * page_bits) + rng.normal(0, 0.3 * ber * page_bits)))
            ecc_cumulative += ecc_errors

            # Vref drift — accelerates near failure
            vref_base = abs(-15.0 * ecr ** 1.5 * vref_multiplier)
            if proximity > 0.7:
                vref_shift = vref_base * (1.0 + 3.0 * ((proximity - 0.7) / 0.3) ** 1.5)
            else:
                vref_shift = vref_base

            # Program time — degrades faster near failure
            prog_base = 500.0 * (1 + 2.0 * ecr ** 2) + rng.normal(0, 20)
            if proximity > 0.7:
                prog_time = prog_base * (1.0 + 2.0 * ((proximity - 0.7) / 0.3))
            else:
                prog_time = prog_base
            prog_times.append(max(100, prog_time))
            if len(prog_times) > 20:
                prog_times = prog_times[-20:]

            # Thermal stress (Arrhenius)
            temp = base_temp + rng.normal(0, 3) + 15 * ecr
            thermal_stress += max(0, temp - 60)

            # WL gradient (simulated stdev of per-WL BER) — spikes near failure
            wl_gradient = 0.0
            if ecr > 0.3:
                wl_gradient = rng.exponential(0.1 * ecr)
                if proximity > 0.7:
                    wl_gradient *= (1.0 + 4.0 * ((proximity - 0.7) / 0.3))
                wl_gradient = min(0.5, wl_gradient)

            # CSBF miss rate (simulated)
            cmr = rng.beta(1, 100) if ecr < 0.5 else rng.beta(2, 50)

            # RHB growth velocity (simulated)
            rgv = rng.exponential(0.5 * ecr)

            # LDPC iteration depth (simulated)
            if ecc_errors > 30:
                lid = min(1.0, ecc_errors / 100.0)
            else:
                lid = ecc_errors / 100.0

            # Program latency drift
            avg_prog = sum(prog_times) / len(prog_times)
            pld = max(0, (avg_prog - 500) / 500)

            # Sample every interval
            if pe_count % sample_interval == 0:
                # Feature vector: S1..S10
                s1_ecr = ecr
                s2_ecd = float(min(100, ecc_errors))
                s3_rda = float(min(50000, read_count))
                s4_pld = min(3.0, pld)
                s5_vsi = min(15.0, vref_shift)
                s6_tss = min(5000.0, thermal_stress)
                s7_wlg = min(0.5, wl_gradient)
                s8_cmr = min(0.1, cmr)
                s9_rgv = min(5.0, rgv)
                s10_lid = min(1.0, lid)

                # Simple f_fused estimate
                W = [0.15, 0.18, 0.12, 0.10, 0.12, 0.08, 0.09, 0.06, 0.05, 0.05]
                norm_vals = [
                    s1_ecr, s2_ecd / 100, s3_rda / 50000, s4_pld / 3,
                    s5_vsi / 15, s6_tss / 5000, s7_wlg / 0.5,
                    s8_cmr / 0.1, s9_rgv / 5, s10_lid,
                ]
                f_fused = sum(w * v for w, v in zip(W, norm_vals))
                f_fused_history.append(f_fused)

                # Estimate beta from f_fused trajectory
                if len(f_fused_history) >= 5:
                    recent = f_fused_history[-20:]
                    n = len(recent)
                    sum_x = n * (n - 1) // 2
                    sum_x2 = n * (n - 1) * (2 * n - 1) // 6
                    sum_y = sum(recent)
                    sum_xy = sum(i * v for i, v in enumerate(recent))
                    denom = n * sum_x2 - sum_x * sum_x
                    if denom > 0:
                        slope_est = (n * sum_xy - sum_x * sum_y) / denom
                    else:
                        slope_est = 0.0

                    # Beta estimate: higher slope → higher beta (wear-out)
                    if slope_est > 0.001:
                        beta_est = min(5.0, 1.0 + slope_est * 100)
                    elif slope_est < -0.001:
                        beta_est = max(0.3, 0.8 + slope_est * 50)
                    else:
                        beta_est = 1.0

                # Engineered interaction / rate features
                ecr_x_ecd = s1_ecr * (s2_ecd / 100)              # wear × error coupling
                ecr_x_vsi = s1_ecr * (s5_vsi / 15)               # wear × voltage shift
                ecd_x_tss = (s2_ecd / 100) * (s6_tss / 5000)     # error × thermal
                pld_x_wlg = (s4_pld / 3) * (s7_wlg / 0.5)       # latency × WL gradient
                # Rate-of-change of f_fused (acceleration)
                if len(f_fused_history) >= 3:
                    accel = f_fused_history[-1] - 2 * f_fused_history[-2] + f_fused_history[-3]
                else:
                    accel = 0.0
                # ECD delta (recent vs cumulative ratio)
                ecd_ratio = s2_ecd / max(1.0, ecc_cumulative / max(1, pe_count) * 100)
                # BER excess: actual vs expected for this wear level (key discriminator)
                expected_ecc = max(0, base_ber * (1 + 150 * (ecr ** 1.8)) * page_bits)
                ber_excess = (s2_ecd - expected_ecc) / max(1.0, expected_ecc) if expected_ecc > 0.1 else 0.0

                # Label: failure within H cycles?
                cycles_to_fail = fail_point - pe_count
                label = 1 if cycles_to_fail <= horizon_H and cycles_to_fail >= 0 else 0

                records.append({
                    'block_id': block_idx,
                    'cycle': pe_count,
                    'S1_ECR': round(s1_ecr, 6),
                    'S2_ECD': round(s2_ecd, 2),
                    'S3_RDA': round(s3_rda, 1),
                    'S4_PLD': round(s4_pld, 4),
                    'S5_VSI': round(s5_vsi, 4),
                    'S6_TSS': round(s6_tss, 2),
                    'S7_WLG': round(s7_wlg, 6),
                    'S8_CMR': round(s8_cmr, 6),
                    'S9_RGV': round(s9_rgv, 4),
                    'S10_LID': round(s10_lid, 4),
                    'beta': round(beta_est, 4),
                    'slope': round(slope_est, 6),
                    'ECR_x_ECD': round(ecr_x_ecd, 6),
                    'ECR_x_VSI': round(ecr_x_vsi, 6),
                    'ECD_x_TSS': round(ecd_x_tss, 6),
                    'PLD_x_WLG': round(pld_x_wlg, 6),
                    'f_accel': round(accel, 6),
                    'ecd_ratio': round(ecd_ratio, 4),
                    'ber_excess': round(ber_excess, 6),
                    'label': label,
                })

            # Reset read count on erase
            if pe_count % 10 == 0:
                read_count = max(0, read_count - 500)

    # Apply zone stress propagation for spatial clustering
    records = zone_stress_propagation(records)

    df = pd.DataFrame(records)

    # Report stats
    total = len(df)
    positive = int(df['label'].sum())
    pct = positive / max(1, total) * 100
    print(f"\nGenerated {total} samples, {positive} positive ({pct:.1f}%)")
    print(f"Blocks simulated: {n_lifecycles}")
    print(f"Zone stress propagation applied to {sum(1 for r in records if r.get('S7_WLG', 0) > 0)} records")

    df.to_csv(output_path, index=False)
    print(f"Saved to: {output_path}")
    return output_path


if __name__ == '__main__':
    generate_training_data()
