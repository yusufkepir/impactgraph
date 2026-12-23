"""Automated verification suite for ImpactGraph physics and digital filters."""
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from impactgraph_core import from_text, suggest_window, integrate, parameters
from signal_filters import savitzky_golay, butterworth_lowpass, estimate_sampling_rate_hz


def test_kinetic_parameters():
    assert abs(parameters("mass_energy", 2, 6)[2] - np.sqrt(6)) < 1e-12
    assert abs(parameters("mass_speed", 2, 3)[1] - 9.0) < 1e-12
    assert abs(parameters("energy_speed", 6, 2)[0] - 3.0) < 1e-12


def test_newtonian_integration_and_energy_balance():
    sample_path = ROOT / "examples" / "H-35-6J.txt"
    sample = from_text(sample_path)
    assert len(sample.time_ms) == 13458
    assert abs(sample.force_N.max() - 949.46) < 1e-6

    warnings = suggest_window(sample)
    assert any("OUTSIDE" in w for w in warnings)
    assert sample.end_ms < 20.0

    result = integrate(sample)
    assert result["rebound_J"] is None
    assert result["energy_residual_error_J"] < 1e-9
    assert 1.0 < result["net_work_J"] < 6.0


def test_savitzky_golay_and_butterworth_filters():
    sample_path = ROOT / "examples" / "H-35-6J.txt"
    sample = from_text(sample_path)
    fs_hz = estimate_sampling_rate_hz(sample.time_ms)
    assert fs_hz > 1000.0

    sg = savitzky_golay(sample.force_N, window_length=31, polyorder=3)
    bw = butterworth_lowpass(sample.force_N, fs_hz=fs_hz, cutoff_hz=2500.0, order=4)

    assert sg.shape == sample.force_N.shape
    assert bw.shape == sample.force_N.shape
    assert np.isfinite(sg).all() and np.isfinite(bw).all()

    # Both filters should reduce high-frequency jitter, agree on peak load (<5%),
    # and conserve total impact impulse (integral F dt) within 1%
    raw_hf = float(np.std(np.diff(sample.force_N)))
    sg_hf = float(np.std(np.diff(sg)))
    bw_hf = float(np.std(np.diff(bw)))
    assert sg_hf < raw_hf
    assert bw_hf < raw_hf
    assert abs(sg.max() - bw.max()) / max(sg.max(), bw.max()) < 0.05

    raw_imp = float(np.trapezoid(sample.force_N, sample.time_ms))
    sg_imp = float(np.trapezoid(sg, sample.time_ms))
    bw_imp = float(np.trapezoid(bw, sample.time_ms))
    assert abs(sg_imp - raw_imp) / abs(raw_imp) < 0.01
    assert abs(bw_imp - raw_imp) / abs(raw_imp) < 0.01


if __name__ == "__main__":
    test_kinetic_parameters()
    test_newtonian_integration_and_energy_balance()
    test_savitzky_golay_and_butterworth_filters()
    print("ALL IMPACTGRAPH TESTS PASSED")
