# ImpactGraph — Low-Velocity Impact (LVI) Signal Filtering & Reproducible Analysis

[![PyPI](https://img.shields.io/pypi/v/impactgraph-lvi.svg)](https://pypi.org/project/impactgraph-lvi/)
[![CI](https://github.com/yusufkepir/impactgraph/actions/workflows/ci.yml/badge.svg)](https://github.com/yusufkepir/impactgraph/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

**ImpactGraph** is a free, open-source Python tool (Desktop App + Command-Line Batch Tool + Python Library) for cleaning noisy sensor data from **drop-weight impact tests** (like **ASTM D7136** and **ISO 6603-2**) and turning raw numbers into **journal-ready graphs and verified physics tables**.

### What does it do in plain English?
When you drop a heavy weight onto a composite or plastic plate in a lab, the force sensor vibrates and records a messy, jagged curve. **ImpactGraph**:
1. **Cleans the noise** using two gold-standard engineering filters (**Savitzky-Golay** and **zero-phase Butterworth**).
2. **Checks the frequency spectrum (FFT)** so you can *see* where real impact physics ends and sensor noise begins — no guessing!
3. **Calculates displacement, velocity, and absorbed work from scratch** using Newton's laws (never trusting black-box machine spreadsheets) and verifies energy conservation to `< 1e-9 J`.
4. **Exports clean 600 DPI PNG, SVG, PDF, OriginLab `.ogs`, Excel `.xlsx`, and batch CSV tables** in one click or one terminal command.

![ImpactGraph Force-Time & Hysteresis](docs/sample_impact_analysis.png)
![ImpactGraph FFT Spectral Diagnostics](docs/sample_fft_spectrum.png)

---

## Easy Setup Guide (Step-by-Step)

You can set up and run ImpactGraph in **two ways**: the **traditional way** (3 simple commands) or with an **AI coding agent** (1 sentence!).

### Option A: Traditional Setup (1 Command via PyPI, or Clone from GitHub)

**Fastest way (PyPI):**
```bash
pip install impactgraph-lvi
impactgraph analyze my_impact_data.txt --out my_results
```

**Or clone with the included sample dataset (`examples/H-35-6J.txt`):**

1. **Install Python 3.10 or newer** from [python.org](https://www.python.org/downloads/) *(on Windows, make sure to check **"Add Python to PATH"** during install)*.
2. **Open your terminal** (Command Prompt / PowerShell on Windows, or Terminal on Mac/Linux) and copy-paste these 3 lines:
   ```bash
   git clone https://github.com/yusufkepir/impactgraph.git
   cd impactgraph
   pip install -r requirements.txt
   ```
3. **Try it right now** using the included real 6 J composite impact file (`examples/H-35-6J.txt`):
   - **Desktop App (Point & Click GUI):**
     ```bash
     python ImpactGraph_Pro_v02.py
     ```
   - **One-Command Analysis (CLI):**
     ```bash
     python cli.py analyze examples/H-35-6J.txt --out my_results
     ```
   - **Batch-Analyze an Entire Folder of 50+ Tests:**
     ```bash
     python cli.py batch examples/ --out my_batch_results
     ```
   Open the `my_results/` folder — your filtered curves, FFT spectrum, and `summary_table.csv` are ready!

---

### Option B: One-Sentence Setup with AI Coding Agents

If you use an AI coding assistant (**Antigravity**, **OpenAI Codex**, or **Claude Code**), you don't even have to memorize commands — just open your agent and paste the prompt below:

#### With Google Antigravity
> *"Clone https://github.com/yusufkepir/impactgraph, install requirements.txt, run the tests to verify everything passes, and run `python cli.py analyze examples/H-35-6J.txt --out demo_results` so I can see the output plots."*

#### With OpenAI Codex (`codex`)
> *"Clone https://github.com/yusufkepir/impactgraph, set up Python dependencies from requirements.txt, verify `python tests/test_impactgraph.py`, and batch-process the `examples/` folder using `cli.py batch`."*

#### With Claude Code (`claude`)
> *"Clone https://github.com/yusufkepir/impactgraph, install its requirements, run `python tests/test_impactgraph.py`, and launch the desktop GUI (`ImpactGraph_Pro_v02.py`) or run `cli.py analyze` on my impact CSV files."*

---

## Scientific Physics & Methodology

Downward-positive vertical impactor kinematics computed strictly from measured force $F(t)$ and time $t$:

$$\frac{dv}{dt} = g - \frac{F(t)}{m}, \qquad v(t) = v_0 + gt - \frac{1}{m}\int F\,dt, \qquad x(t) = \int v\,dt$$
$$W(t) = \int F\,dx, \qquad K(t) = \frac{1}{2}m v(t)^2, \qquad \text{Residual} = E_0 + mgx - K - W < 10^{-9}\text{ J}$$

- **Savitzky-Golay (`signal_filters.py`):** Local polynomial smoothing that preserves sharp delamination peaks.
- **Zero-Phase Butterworth (`signal_filters.py`):** Uses `scipy.signal.filtfilt` if installed, or an exact zero-phase FFT fallback in pure NumPy.
- **FFT Spectral Cutoff Diagnostics (`spectral_analysis.py`):** Computes the one-sided amplitude spectrum, $f_{95}$/$f_{99}$ cumulative energy frequencies, and recommends a physically defensible cutoff frequency $f_c$.

---

## Programmatic Python API

```python
from pathlib import Path
from cli import analyze_specimen, run_batch

# Analyze a single test file (returns full ASTM/ISO metrics dict + saves plots)
summary = analyze_specimen(Path("examples/H-35-6J.txt"), out_dir=Path("results"))
print(summary)

# Batch-process an entire folder into summary_table.csv
rows = run_batch(Path("examples"), out_dir=Path("batch_results"))
```

---

## Running Automated Tests
```bash
python tests/test_impactgraph.py
```

---

## Citation & License
Released under the [MIT License](LICENSE). If you use **ImpactGraph** in academic work, please cite it using [`CITATION.cff`](CITATION.cff).

---

## Free & Open-Source Scientific Suite

Explore all zero-install browser tools and Python packages (MIT licensed, no login, no data uploads):

| Category | Tools |
| :--- | :--- |
| **Publishing & Statistics** | [figprep](https://yusufkepir.github.io/figprep/) · [labstats](https://yusufkepir.github.io/labstats/) · [sciplot-free](https://yusufkepir.github.io/sciplot-free/) · [curvegrab](https://yusufkepir.github.io/curvegrab/) · [bibdoctor](https://github.com/yusufkepir/bibdoctor) · [scicheck](https://yusufkepir.github.io/scicheck/) |
| **Thermal & Spectroscopy** | [dma-insight](https://yusufkepir.github.io/dma-insight/) · [dsc-insight](https://yusufkepir.github.io/dsc-insight/) · [ftir-insight](https://yusufkepir.github.io/ftir-insight/) · [tga-insight](https://yusufkepir.github.io/tga-insight/) |
| **Mechanics, SEM & Composites** | [tensile-insight](https://yusufkepir.github.io/tensile-insight/) · [tensilelab (PyPI)](https://github.com/yusufkepir/tensilelab) · [impactgraph (PyPI)](https://github.com/yusufkepir/impactgraph) · [sem-measure](https://yusufkepir.github.io/sem-measure/) · [composite-mix](https://yusufkepir.github.io/composite-mix/) · [polyphase-lab](https://yusufkepir.github.io/polyphase-lab/) |

> **Feedback & Use:** These tools are actively being improved — feel free to use them with or without acknowledgement (no DOI required). Found a bug or have a feature request? Please open an issue on GitHub!
