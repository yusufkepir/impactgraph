"""Digital signal filtering utilities for low-velocity impact (LVI) force-time data.

Implements Savitzky-Golay polynomial smoothing and zero-phase Butterworth low-pass
filtering (using SciPy when available, with a pure-NumPy fallback so the library
remains lightweight and reproducible).
"""
from __future__ import annotations
import math
import numpy as np

try:
    from scipy.signal import butter as _scipy_butter, filtfilt as _scipy_filtfilt, savgol_filter as _scipy_savgol
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False


def savitzky_golay(signal: np.ndarray, window_length: int = 21, polyorder: int = 3) -> np.ndarray:
    """Apply a Savitzky-Golay polynomial smoothing filter to a 1D signal.

    Parameters
    ----------
    signal : np.ndarray
        1D array of measured force (N) or acceleration values.
    window_length : int
        Odd window size (>= polyorder + 2). Automatically adjusted to odd if even.
    polyorder : int
        Polynomial order for local least-squares fit (typically 2 or 3).
    """
    y = np.asarray(signal, dtype=float)
    if y.ndim != 1 or len(y) < 5:
        raise ValueError("Signal must be a 1D array with at least 5 samples.")

    w = int(window_length)
    if w % 2 == 0:
        w += 1
    w = min(w, len(y) if len(y) % 2 == 1 else len(y) - 1)
    if w <= polyorder:
        raise ValueError("window_length must be greater than polyorder.")

    if _HAS_SCIPY:
        return _scipy_savgol(y, window_length=w, polyorder=polyorder, mode="interp")

    # Pure-NumPy least-squares Savitzky-Golay kernel
    half = w // 2
    x = np.arange(-half, half + 1, dtype=float)
    vandermonde = np.vander(x, polyorder + 1, increasing=True)
    pinv = np.linalg.pinv(vandermonde)
    coeffs = pinv[0]

    # Mirror-pad edges to avoid boundary drop-off
    padded = np.pad(y, (half, half), mode="reflect")
    return np.convolve(padded, coeffs[::-1], mode="valid")


def butterworth_lowpass(
    signal: np.ndarray,
    fs_hz: float,
    cutoff_hz: float,
    order: int = 4,
) -> np.ndarray:
    """Apply a zero-phase Butterworth low-pass filter to a 1D impact signal.

    Uses ``scipy.signal.butter`` + ``filtfilt`` when SciPy is installed, and falls
    back to an exact zero-phase frequency-domain Butterworth transfer function
    ``|H(f)|^2 = 1 / (1 + (f / fc)^(2*order))`` in pure NumPy otherwise.
    """
    y = np.asarray(signal, dtype=float)
    if y.ndim != 1 or len(y) < 8:
        raise ValueError("Signal must be a 1D array with at least 8 samples.")
    if fs_hz <= 0 or cutoff_hz <= 0 or cutoff_hz >= fs_hz * 0.5:
        raise ValueError("cutoff_hz must be strictly between 0 and Nyquist (fs_hz / 2).")

    if _HAS_SCIPY:
        b, a = _scipy_butter(order, cutoff_hz / (0.5 * fs_hz), btype="low")
        return _scipy_filtfilt(b, a, y)

    # Pure-NumPy zero-phase Butterworth filter (mirror-padded FFT to minimize ringing)
    pad = min(len(y) - 1, max(32, len(y) // 10))
    padded = np.pad(y, (pad, pad), mode="reflect")
    freqs = np.fft.rfftfreq(len(padded), d=1.0 / fs_hz)
    # Zero-phase forward-backward response corresponds to |H(f)|^2
    h2 = 1.0 / (1.0 + (freqs / cutoff_hz) ** (2 * order))
    filtered = np.fft.irfft(np.fft.rfft(padded) * h2, n=len(padded))
    return filtered[pad : pad + len(y)]


def estimate_sampling_rate_hz(time_ms: np.ndarray) -> float:
    """Estimate uniform sampling frequency in Hz from a time vector in milliseconds."""
    t = np.asarray(time_ms, dtype=float)
    dt_ms = float(np.median(np.diff(t)))
    if dt_ms <= 0:
        raise ValueError("time_ms must be strictly increasing.")
    return 1000.0 / dt_ms
