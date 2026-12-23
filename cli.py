"""Command-line interface for ImpactGraph (single-specimen & batch folder analysis).

Usage examples:
  python cli.py analyze examples/H-35-6J.txt --out results/
  python cli.py batch examples/ --out results/ --cutoff 2200
"""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from impactgraph_core import from_text, suggest_window, integrate
from signal_filters import savitzky_golay, butterworth_lowpass, estimate_sampling_rate_hz
from spectral_analysis import compute_fft_psd


def analyze_specimen(
    file_path: Path,
    out_dir: Path,
    sg_window: int = 31,
    sg_poly: int = 3,
    cutoff_hz: float | None = None,
    save_plots: bool = True,
) -> dict:
    """Run full physics + digital filtering + FFT diagnostics on one impact file."""
    test = from_text(file_path)
    suggest_window(test)
    res = integrate(test)

    fs_hz = estimate_sampling_rate_hz(test.time_ms)
    mask = (test.time_ms >= test.start_ms) & (test.time_ms <= test.end_ms)
    # Compute FFT on the active contact window so post-impact idle noise does not skew PSD
    fft = compute_fft_psd(test.time_ms[mask], test.force_N[mask])
    fc = float(cutoff_hz) if cutoff_hz is not None else float(fft["recommended_cutoff_hz"])

    sg = savitzky_golay(test.force_N, window_length=sg_window, polyorder=sg_poly)
    bw = butterworth_lowpass(test.force_N, fs_hz=fs_hz, cutoff_hz=fc, order=4)

    # Initial impact bending stiffness (linear Force vs Displacement slope, 8%–40% of peak load)
    disp = np.asarray(res["displacement_mm"], dtype=float)
    f_res = np.asarray(res["force_N"], dtype=float)
    peak_idx = int(np.argmax(f_res))
    peak_f = float(f_res[peak_idx])
    stiff_mask = (np.arange(len(f_res)) <= peak_idx) & (f_res >= 0.08 * peak_f) & (f_res <= 0.40 * peak_f)
    if int(np.sum(stiff_mask)) >= 5 and float(np.ptp(disp[stiff_mask])) > 1e-6:
        init_stiffness = float(np.polyfit(disp[stiff_mask], f_res[stiff_mask], 1)[0])
    else:
        init_stiffness = 0.0

    summary = {
        "specimen": test.name,
        "source_file": file_path.name,
        "samples": int(len(test.time_ms)),
        "sampling_rate_hz": round(fs_hz, 2),
        "nominal_energy_J": round(float(test.energy_J), 3),
        "mass_kg": round(float(test.mass_kg), 4),
        "contact_start_ms": round(float(test.start_ms), 4),
        "contact_end_ms": round(float(test.end_ms), 4),
        "raw_peak_force_N": round(float(np.max(test.force_N[mask])), 3),
        "sg_peak_force_N": round(float(np.max(sg[mask])), 3),
        "bw_peak_force_N": round(float(np.max(bw[mask])), 3),
        "initial_stiffness_N_mm": round(init_stiffness, 2),
        "max_displacement_mm": round(float(np.max(res["displacement_mm"])), 3),
        "net_work_J": round(float(res["net_work_J"]), 4),
        "energy_residual_error_J": float(f"{res['energy_residual_error_J']:.3e}"),
        "fft_f95_hz": round(float(fft["f95_hz"]), 1),
        "fft_f99_hz": round(float(fft["f99_hz"]), 1),
        "butterworth_cutoff_hz": round(fc, 1),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    if save_plots:
        # 1. Force-Time & Hysteresis Plot
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4), dpi=180)
        ax1.plot(test.time_ms[mask], test.force_N[mask], color="#94a3b8", lw=0.8, alpha=0.75, label="Raw Sensor Data")
        ax1.plot(test.time_ms[mask], sg[mask], color="#0072B2", lw=1.6, label=f"Savitzky-Golay (w={sg_window}, p={sg_poly})")
        ax1.plot(test.time_ms[mask], bw[mask], color="#D55E00", lw=1.4, ls="--", label=f"Butterworth LP (fc={fc:.0f} Hz)")
        ax1.set_title(f"Force-Time Filtering ({test.name})", fontsize=11, fontweight="bold")
        ax1.set_xlabel("Time (ms)")
        ax1.set_ylabel("Force (N)")
        ax1.grid(True, alpha=0.3)
        ax1.legend(frameon=True, fontsize=8.5)

        ax2.plot(res["displacement_mm"], res["force_N"], color="#009E73", lw=1.5, label=f"Net Work = {res['net_work_J']:.2f} J")
        ax2.set_title("Force-Displacement Hysteresis Curve", fontsize=11, fontweight="bold")
        ax2.set_xlabel("Displacement (mm)")
        ax2.set_ylabel("Force (N)")
        ax2.grid(True, alpha=0.3)
        ax2.legend(frameon=True, fontsize=9)
        plt.tight_layout()
        plt.savefig(out_dir / f"{test.name}_curves.png", dpi=180)
        plt.close(fig)

        # 2. FFT Spectral Diagnostic Plot
        fig2, ax = plt.subplots(figsize=(7.5, 4.0), dpi=180)
        freqs = fft["freqs_hz"]
        amp = fft["amplitude"]
        f_lim = min(float(fs_hz * 0.25), max(fc * 4.0, 10000.0))
        fmask = (freqs > 0) & (freqs <= f_lim)
        ax.semilogy(freqs[fmask], amp[fmask] + 1e-6, color="#0072B2", lw=1.1, label="FFT Amplitude Spectrum")
        ax.axvline(fft["f95_hz"], color="#009E73", ls=":", lw=1.4, label=f"95% Energy ({fft['f95_hz']:.0f} Hz)")
        ax.axvline(fc, color="#D55E00", ls="--", lw=1.6, label=f"Butterworth Cutoff ({fc:.0f} Hz)")
        ax.set_title(f"Spectral Noise Diagnostics — {test.name}", fontsize=11, fontweight="bold")
        ax.set_xlabel("Frequency (Hz)")
        ax.set_ylabel("Amplitude (N, log scale)")
        ax.grid(True, which="both", alpha=0.25)
        ax.legend(frameon=True, fontsize=8.5)
        plt.tight_layout()
        plt.savefig(out_dir / f"{test.name}_fft_spectrum.png", dpi=180)
        plt.close(fig2)

    return summary


def run_batch(
    folder: Path,
    out_dir: Path,
    sg_window: int = 31,
    sg_poly: int = 3,
    cutoff_hz: float | None = None,
    save_plots: bool = True,
) -> list[dict]:
    """Process all .txt and .csv files in a folder and export summary_table.csv."""
    files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".txt", ".csv")])
    if not files:
        raise FileNotFoundError(f"No .txt or .csv impact data files found in {folder}")

    summaries = []
    for f in files:
        summaries.append(
            analyze_specimen(
                f,
                out_dir=out_dir,
                sg_window=sg_window,
                sg_poly=sg_poly,
                cutoff_hz=cutoff_hz,
                save_plots=save_plots,
            )
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "summary_table.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summaries[0].keys()))
        writer.writeheader()
        writer.writerows(summaries)

    (out_dir / "summary_table.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    return summaries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="impactgraph",
        description="ImpactGraph CLI — Reproducible ASTM D7136 / ISO 6603-2 Low-Velocity Impact Analyzer",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="Analyze a single .txt/.csv impact data file")
    p_an.add_argument("file", type=Path, help="Path to raw force-time file")
    p_an.add_argument("--out", type=Path, default=Path("impactgraph_output"), help="Output folder")
    p_an.add_argument("--sg-window", type=int, default=31, help="Savitzky-Golay odd window size")
    p_an.add_argument("--cutoff", type=float, default=None, help="Butterworth cutoff Hz (auto from FFT if omitted)")
    p_an.add_argument("--no-plots", action="store_true", help="Skip PNG plot generation")

    p_ba = sub.add_parser("batch", help="Batch-analyze every .txt/.csv file in a folder")
    p_ba.add_argument("folder", type=Path, help="Folder containing impact data files")
    p_ba.add_argument("--out", type=Path, default=Path("impactgraph_batch_output"), help="Output folder")
    p_ba.add_argument("--sg-window", type=int, default=31, help="Savitzky-Golay odd window size")
    p_ba.add_argument("--cutoff", type=float, default=None, help="Butterworth cutoff Hz (auto from FFT if omitted)")
    p_ba.add_argument("--no-plots", action="store_true", help="Skip PNG plot generation")

    args = parser.parse_args(argv)
    if args.command == "analyze":
        summary = analyze_specimen(
            args.file,
            out_dir=args.out,
            sg_window=args.sg_window,
            cutoff_hz=args.cutoff,
            save_plots=not args.no_plots,
        )
        print(json.dumps(summary, indent=2))
    elif args.command == "batch":
        rows = run_batch(
            args.folder,
            out_dir=args.out,
            sg_window=args.sg_window,
            cutoff_hz=args.cutoff,
            save_plots=not args.no_plots,
        )
        print(f"Processed {len(rows)} specimen(s). Summary saved to {args.out / 'summary_table.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
