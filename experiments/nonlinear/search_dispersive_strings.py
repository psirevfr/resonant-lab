"""Local-only research: broadband hammer excitation through dispersive string loops.

This does not change Resonant Lab's product code or web preview. It compares a
few compact physical-model-inspired topologies against the same piano2 excerpt
and weighted objective used by the existing local report.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy import optimize, signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from lab.audio import excerpt, read_wav
from lab.metrics import Objective
from lab.schema import Patch, Weights
from lab.graph import render


FS = 48_000
DURATION = 3.0
WEIGHTS = Weights(time=.1, spectral=.25, spectrogram=.5, envelope=.15, attack=.25)


def loop_response(exciter: np.ndarray, fs: int, f0: float, feedback: float,
                  dispersion: float, loss: float) -> np.ndarray:
    """Feedback delay string with fractional delay, allpass dispersion and loss LP.

    H(z)=1/(1-G(z)); G(z) is a delayed, dispersive, lossy loop. ``dispersion``
    is the stable first-order allpass coefficient. ``loss`` is a stable one-pole
    damping filter coefficient. scipy's compiled lfilter executes the resulting
    sparse high-order recurrence without a Python sample loop.
    """
    delay = fs / f0
    integer = int(np.floor(delay))
    frac = delay - integer
    delay_b = np.zeros(integer + 2)
    delay_b[integer] = 1.0 - frac
    delay_b[integer + 1] = frac

    # A(z)=(a+z^-1)/(1+a z^-1), |a|<1.
    ap_b = np.array([dispersion, 1.0])
    ap_a = np.array([1.0, dispersion])
    # Unit-DC low-pass with a stable pole at loss (0 <= loss < 1).
    lp_b = np.array([1.0 - loss])
    lp_a = np.array([1.0, -loss])
    loop_b = feedback * np.convolve(np.convolve(delay_b, ap_b), lp_b)
    loop_a = np.convolve(ap_a, lp_a)
    denominator = np.zeros(max(len(loop_a), len(loop_b)))
    denominator[:len(loop_a)] += loop_a
    denominator[:len(loop_b)] -= loop_b
    # H(z)=loop_a/(loop_a-loop_b), with output equal to the string travelling wave.
    return signal.lfilter(loop_a, denominator, exciter)


def make_excitation(n: int, fs: int, onset: float, kind: str, seed: int = 42,
                    width: float = .0023) -> np.ndarray:
    x = np.zeros(n)
    start = min(n - 1, max(0, round(onset * fs)))
    if kind == "impulse":
        x[start] = 1.0
    else:
        count = min(n - start, max(1, round(width * fs)))
        rng = np.random.default_rng(seed)
        # A reproducible broadband hammer burst with a short decay.
        t = np.arange(count) / fs
        x[start:start + count] = rng.normal(size=count) * np.exp(-t / max(width / 2, 1 / fs))
    return x


def basis_for(z: np.ndarray, x_exc: np.ndarray, fs: int, count: int,
              dispersed: bool) -> np.ndarray:
    stride = 4 if dispersed else 3
    basis = []
    for i in range(count):
        j = i * stride
        f0 = z[j]
        feedback = z[j + 1]
        dispersion = z[j + 2] if dispersed else 0.0
        loss = z[j + 3] if dispersed else z[j + 2]
        basis.append(loop_response(x_exc, fs, f0, feedback, dispersion, loss))
    return np.asarray(basis)


def score(y: np.ndarray, target: np.ndarray, objective: Objective) -> dict:
    terms = objective.components(y)
    return {"error": terms["total"], "components": terms}


def fit_topology(target: np.ndarray, objective: Objective, fs: int, count: int,
                 dispersed: bool, excitation_kind: str, onset: float,
                 budget: int = 160) -> dict:
    n = len(target)
    x_exc = make_excitation(n, fs, onset, excitation_kind)
    # The measured mode clusters suggest three slightly detuned piano strings.
    initial_f0s = [438.45, 439.18, 441.55][:count]
    z0, bounds = [], []
    for i, f0 in enumerate(initial_f0s):
        z0.append(f0); bounds.append((f0 - 1.5, f0 + 1.5))
        z0.append(.996); bounds.append((.90, .9998))
        if dispersed:
            z0.append(-.10); bounds.append((-.98, .98))
        z0.append(.12); bounds.append((.0, .85))

    # Fit a global excitation level separately to keep the search conditioned.
    def render(z):
        basis = basis_for(z, x_exc, fs, count, dispersed)
        # Solve the linear output gains exactly at each nonlinear proposal.
        gains, *_ = np.linalg.lstsq(basis.T, target, rcond=1e-10)
        return basis.T @ gains

    def objective_fn(z):
        return objective(render(z))

    start = perf_counter()
    seed_err = float(objective_fn(np.asarray(z0)))
    fit = optimize.minimize(objective_fn, z0, method="Powell", bounds=bounds,
                            options={"maxfev": budget, "maxiter": 5,
                                     "xtol": .002, "ftol": .0002})
    y = render(fit.x)
    return {
        "strings": count,
        "dispersion_allpass": dispersed,
        "excitation": excitation_kind,
        "initial_error": seed_err,
        "final": score(y, target, objective),
        "solver": {"method": "Powell", "success": bool(fit.success),
                   "message": str(fit.message), "iterations": int(fit.nit),
                   "evaluations": int(fit.nfev), "runtime_seconds": perf_counter() - start},
        "parameters": np.asarray(fit.x).tolist(),
        "topology_blocks": count + (3 if count > 1 else 2),
    }


def main() -> None:
    wav = (ROOT.parent / "piano2.wav").read_bytes()
    x = excerpt(read_wav(wav, "piano2"), 0, DURATION, FS)
    objective = Objective(x, FS, WEIGHTS)
    baseline_path = ROOT / "examples/piano2-48-modes-under5-midi-optimized.monpatch"
    baseline = Patch.model_validate_json(baseline_path.read_text())
    baseline_error = objective(render(baseline))

    # A 10.5 ms onset is taken from the fitted piano model and held fixed.
    # All alternatives use identical full-rate, 3-second input and weights.
    results = []
    for excitation_kind in ("impulse", "burst"):
        for count, dispersed in ((1, False), (3, False), (3, True)):
            result = fit_topology(x, objective, FS, count, dispersed,
                                  excitation_kind, onset=.0108, budget=120)
            results.append(result)
            print(json.dumps({"excitation": excitation_kind, "strings": count,
                              "dispersed": dispersed,
                              "seed_error": result["initial_error"],
                              "final_error": result["final"]["error"],
                              **result["solver"]}, ensure_ascii=False), flush=True)

    report = {
        "schema_version": 1,
        "scope": "offline experiment only; no application/frontend/website changes",
        "date": "2026-12-13",
        "target": {"file": "piano2.wav", "sha256": "eea0a8d09b0d578cdecbb6c7195550b18e34c87b20a4a479874296d08cdd17ee",
                   "sample_rate": FS, "duration_seconds": DURATION},
        "objective": {"implementation": "backend/lab/metrics.py Objective",
                      "weights": WEIGHTS.model_dump(),
                      "interpretation": "same weighted numerical score, not a perceptual metric"},
        "reference": {"file": str(baseline_path.relative_to(ROOT)),
                      "modal_sine_count": 48, "weighted_error": baseline_error},
        "model": "broadband impulse or fixed-seed short noise burst -> 1 or 3 dispersive feedback delay strings -> summed output",
        "results": results,
        "limits": ["research-only loop DSP model; current Patch graph cannot represent feedback cycles",
                   "no SPICE or physical BOM validated", "fitted to one recording and one note only",
                   "the noise seed is fixed for reproducibility; physical noise is stochastic"],
    }
    output = ROOT / "experiments/nonlinear/dispersive-string-results.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"Report: {output}")


if __name__ == "__main__":
    main()
