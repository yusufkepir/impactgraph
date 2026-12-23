# ImpactGraph — Low-Velocity Impact (LVI) Signal Filtering & Reproducible Analysis

[![CI](https://github.com/yusufkepir/impactgraph/actions/workflows/ci.yml/badge.svg)](https://github.com/yusufkepir/impactgraph/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

**ImpactGraph** is an open-source scientific Python toolkit and desktop GUI for analyzing raw experimental force–time data from **low-velocity drop-weight impact testers** (e.g., CEAST / Instron / custom rigs following **ASTM D7136** and **ISO 6603-2** standards).

Unlike black-box instrument spreadsheets, ImpactGraph **never trusts vendor-computed displacement or energy columns** as inputs. It reads only raw measured force $F(t)$ and time $t$, applies transparent **Savitzky-Golay** and **zero-phase Butterworth** digital signal smoothing, performs reproducible Newtonian integration with explicit energy-balance verification, and exports publication-ready figures (600 DPI PNG, SVG, PDF, OriginLab `.ogs`, and editable Excel workbooks).

![ImpactGraph Sample Analysis](docs/sample_impact_analysis.png)

---

## Key Features

- **Digital Signal Filtering (`signal_filters.py`):**
  - **Savitzky-Golay** polynomial smoothing filter for preserving sharp impact peaks and delamination load drops.
  - **Zero-phase Butterworth** low-pass filter (`scipy.signal.filtfilt` with a pure-NumPy zero-phase FFT fallback).
- **Reproducible Newtonian Physics (`impactgraph_core.py`):**
  - Downward-positive vertical impactor model:
    $$\frac{dv}{dt} = g - \frac{F(t)}{m}, \qquad v(t) = v_0 + gt - \frac{1}{m}\int F\,dt, \qquad x(t) = \int v\,dt$$
    $$W(t) = \int F\,dx, \qquad K(t) = \frac{1}{2}m v(t)^2$$
  - Automatic energy-balance residual verification ($E_0 + mgx - K - W < 10^{-9}\text{ J}$).
  - Explicit scientific guardrails: warns when contact separation is unverified and refuses to invent rebound energy or overwrite raw sensor baselines silently.
- **8 Standard Impact Plots & Publication Exports:**
  - Force–Time, Force–Displacement (hysteresis), Velocity–Time, Displacement–Time, Transferred Work–Time, Transferred Work–Displacement, Kinetic Energy–Time, and Energy Balance–Time.
  - One-click export to **600 DPI PNG**, **SVG**, **PDF**, **OriginLab LabTalk (`.ogs` + `.csv`)**, multi-test comparison overlays, and structured **Excel (`.xlsx`)**.
- **Desktop GUI (`ImpactGraph_Pro_v02.py`) + Multi-Sheet CEAST Excel Reader:**
  - Load individual `.txt`/`.csv` files (comma or dot decimals) or multi-sheet experimental workbooks.

---

## Quick Start

```bash
git clone https://github.com/yusufkepir/impactgraph.git
cd impactgraph
pip install -r requirements.txt
```

### Launch the Desktop GUI
```bash
python ImpactGraph_Pro_v02.py
```

### Programmatic Python API (Filtering + Integration)
```python
from impactgraph_core import from_text, suggest_window, integrate
from signal_filters import savitzky_golay, butterworth_lowpass, estimate_sampling_rate_hz

# 1. Load raw drop-weight force-time data (6 J composite impact example included)
test = from_text("examples/H-35-6J.txt")
suggest_window(test)

# 2. Apply Savitzky-Golay or zero-phase Butterworth noise smoothing
fs_hz = estimate_sampling_rate_hz(test.time_ms)
force_sg = savitzky_golay(test.force_N, window_length=31, polyorder=3)
force_bw = butterworth_lowpass(test.force_N, fs_hz=fs_hz, cutoff_hz=2500.0, order=4)

# 3. Integrate Newtonian kinematics and verify energy balance
result = integrate(test)
print(f"Peak Force: {test.force_N.max():.2f} N")
print(f"Net Transferred Work: {result['net_work_J']:.3f} J")
print(f"Energy Balance Residual: {result['energy_residual_error_J']:.2e} J")
```

---

## Running Tests
```bash
python tests/test_impactgraph.py
```

---

## Citation & License
Released under the [MIT License](LICENSE). If you use **ImpactGraph** in academic research, please cite it using the metadata in [`CITATION.cff`](CITATION.cff).
