# Changelog

All notable changes to **ImpactGraph** are documented in this file.

## [0.3.0] - 2026-12-23
### Added
- `spectral_analysis.py`: Contact-window FFT Power Spectral Density (PSD), $f_{95}$ / $f_{99}$ energy bands, and automatic Butterworth cutoff frequency recommendation.
- `cli.py`: Command-line interface supporting single-specimen (`analyze`) and multi-specimen folder (`batch`) processing with `summary_table.csv` / JSON and diagnostic plots.
- Beginner-friendly English README with traditional and AI coding agent (Antigravity, OpenAI Codex, Claude Code) setup guides.
- GitHub Actions CI across Python 3.11 & 3.12.

## [0.2.0] - 2026-12-23
### Added
- Initial open-source scientific release under MIT License.
- `impactgraph_core.py`: Reproducible Newtonian kinematics integration ($dv/dt = g - F/m$) with `< 1e-9 J` energy-balance verification.
- `signal_filters.py`: Savitzky-Golay polynomial smoother and zero-phase Butterworth low-pass filter (SciPy + pure-NumPy fallback).
- `ImpactGraph_Pro_v02.py`: Desktop GUI with 8 standard impact plots and OriginLab `.ogs` / Excel / 600 DPI PNG / SVG / PDF export.
- `CITATION.cff`, `pyproject.toml`, `CONTRIBUTING.md`, and regression test suite.
