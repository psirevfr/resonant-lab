"""Reproducibly compare low-source piano synthesis proposals on a WAV.

No audio is written to the report. The optional PCM16 result is only a
same-sample playback lower bound, never a generated-model candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from lab.analysis import analyze  # noqa: E402
from lab.audio import excerpt, read_wav  # noqa: E402
from lab.graph import render  # noqa: E402
from lab.identify import modal_patch  # noqa: E402
from lab.impact import fit_impact  # noqa: E402
from lab.instrument import physical_count  # noqa: E402
from lab.metrics import Objective  # noqa: E402
from lab.nonlinear_fit import architecture, fit_architecture, refine_shared  # noqa: E402
from lab.schema import Weights  # noqa: E402


def revision() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def measure(patch, target: np.ndarray, objective: Objective, elapsed: float) -> dict:
    samples = render(patch)
    return {
        "name": patch.name,
        "seconds": elapsed,
        "sine_sources": sum(node.type in ("modal", "oscillator") for node in patch.nodes),
        "graph_blocks": len(patch.nodes),
        "expanded_physical_blocks": physical_count(patch),
        "errors": objective.components(samples),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav", type=Path, default=ROOT.parent / "piano.wav")
    parser.add_argument("--duration", type=float, default=3.0)
    parser.add_argument("--max-sines", type=int, default=9)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument(
        "--full-rate-refinement",
        action="store_true",
        help="Lancer aussi l’affinage global plein débit, plus coûteux.",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.max_sines <= 9:
        parser.error("--max-sines doit rester entre 1 et 9.")
    if not 0.05 <= args.duration <= 12:
        parser.error("--duration doit être entre 0,05 et 12 secondes.")
    if not 1 <= args.budget <= 1000:
        parser.error("--budget doit être entre 1 et 1000.")

    wav_path = args.wav.expanduser().resolve()
    if not wav_path.is_file():
        parser.error(f"WAV introuvable : {wav_path.name}")

    source = read_wav(wav_path.read_bytes(), wav_path.name)
    sample_rate = 44100
    source_duration = len(source.samples) / source.sample_rate
    target = excerpt(source, 0, min(args.duration, source_duration), sample_rate)
    if target.ndim != 1 or not np.isfinite(target).all():
        parser.error("La référence mono contient une forme ou des valeurs invalides.")

    started = time.perf_counter()
    features = analyze(target, sample_rate, 24)
    analysis_seconds = time.perf_counter() - started
    objective = Objective(target, sample_rate, Weights())

    seed = modal_patch(features, sample_rate, len(target) / sample_rate, args.max_sines)
    candidates = [measure(seed, target, objective, 0.0)]

    processing = architecture(seed, "excitation-partagee")
    started = time.perf_counter()
    fitted, fit_details = fit_architecture(processing, target, Weights(), budget=args.budget)
    fit_seconds = time.perf_counter() - started
    seed_error = objective(render(processing))
    fitted_error = objective(render(fitted))
    processing = fitted if fitted_error < seed_error else processing
    refinement_seconds = 0.0
    refinement_calls = 0
    if args.full_rate_refinement:
        started = time.perf_counter()
        processing, refinement_calls = refine_shared(processing, target, objective)
        refinement_seconds = time.perf_counter() - started
    candidates.append(measure(processing, target, objective, fit_seconds + refinement_seconds))

    started = time.perf_counter()
    impact = fit_impact(processing, target, features, objective)
    impact_seconds = time.perf_counter() - started
    if impact is not None:
        candidates.append(measure(impact, target, objective, impact_seconds))

    # Quantisation-only counterfactual. This replays the same waveform and is
    # deliberately excluded from the procedural synthesis candidate ranking.
    pcm16 = np.rint(np.clip(target, -1.0, 32767.0 / 32768.0) * 32768.0) / 32768.0
    replay_error = objective.components(pcm16)
    report = {
        "benchmark": "resonant-piano-source-budget-v1",
        "commit": revision(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "input": {
            "filename": wav_path.name,
            "sha256_mono_excerpt": hashlib.sha256(target.tobytes()).hexdigest(),
            "duration_seconds": len(target) / sample_rate,
            "sample_rate": sample_rate,
            "f0_estimate_hz": features.get("f0"),
            "identified_partials": len(features.get("partials", [])),
            "sine_source_limit": args.max_sines,
        },
        "weights": Weights().model_dump(),
        "target_weighted_error": 0.05,
        "analysis_seconds": analysis_seconds,
        "processing_search": {
            **fit_details,
            "search_seconds": fit_seconds,
            "full_rate_refinement_seconds": refinement_seconds,
            "full_rate_refinement_calls": refinement_calls,
            "seed_error": seed_error,
            "fitted_error": fitted_error,
            "impact_search_seconds": impact_seconds,
        },
        "procedural_candidates": candidates,
        "best_procedural_error": min(row["errors"]["total"] for row in candidates),
        "same_waveform_pcm16_playback_lower_bound": {
            "is_synthesis_candidate": False,
            "description": "Quantisation of the reference samples only; no sound model or source separation.",
            "errors": replay_error,
        },
        "interpretation": (
            "The weighted relative objective is a signal comparison, not a subjective "
            "percentage of perceived resemblance. PCM playback is not evidence that "
            "a procedural or analog model reached the target."
        ),
    }
    rendered = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.output:
        output = args.output.resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
