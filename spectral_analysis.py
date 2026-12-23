"""FFT Power Spectral Density (PSD) and cutoff-frequency diagnostics for LVI impact data.

Helps researchers choose a physically defensible Butterworth low-pass cutoff frequency
instead of guessing arbitrarily, by separating the low-frequency structural impact
pulse from high-frequency piezoelectric transducer ringing and electronic noise.
"""
from __future__ import annotations
import numpy as np

from signal_filters import estimate_sampling_rate_hz


def compute_fft_psd(time_ms: np.ndarray, force_N: np.ndarray) -> dict[str, np.ndarray | float]:
    """Compute one-sided FFT amplitude spectrum, PSD, and recommended cutoff frequency.

    Returns
    -------
    dict with keys:
      - ``fs_hz``: estimated sampling frequency (Hz)
      - ``freqs_hz``: frequency bins (Hz)
      - ``amplitude``: one-sided FFT amplitude spectrum (N)
      - ``psd``: normalized power spectral density
      - ``f95_hz`` / ``f99_hz``: frequencies enclosing 95% and 99% of signal energy
      - ``recommended_cutoff_hz``: conservative Butterworth low-pass cutoff (Hz)
    """
    t = np.asarray(time_ms, dtype=float)
    f = np.asarray(force_N, dtype=float)
    if len(t) < 16 or len(t) != len(f):
        raise ValueError("time_ms and force_N must be equal-length 1D arrays (>=16 samples).")

    fs_hz = estimate_sampling_rate_hz(t)
    # Remove DC offset and apply Hann window to reduce spectral leakage
    f_zero = f - float(np.mean(f))
    window = np.hanning(len(f_zero))
    spec = np.fft.rfft(f_zero * window)
    freqs_hz = np.fft.rfftfreq(len(f_zero), d=1.0 / fs_hz)

    amplitude = (2.0 / np.sum(window)) * np.abs(spec)
    psd = amplitude ** 2
    total_power = float(np.sum(psd)) + 1e-18
    cum_energy = np.cumsum(psd) / total_power

    f95_hz = float(freqs_hz[int(np.searchsorted(cum_energy, 0.95))])
    f99_hz = float(freqs_hz[int(np.searchsorted(cum_energy, 0.99))])

    # Conservative physical cutoff: slightly above f99, clamped safely inside [500 Hz, 0.35 * fs]
    nyquist = 0.5 * fs_hz
    raw_rec = max(f99_hz * 1.25, 1000.0)
    recommended_cutoff_hz = float(min(max(raw_rec, 500.0), nyquist * 0.7))

    return {
        "fs_hz": fs_hz,
        "freqs_hz": freqs_hz,
        "amplitude": amplitude,
        "psd": psd,
        "f95_hz": f95_hz,
        "f99_hz": f99_hz,
        "recommended_cutoff_hz": recommended_cutoff_hz,
    }
