"""Engine registry and safe parameter validation for the FrontierForge GUI."""
from __future__ import annotations

import math
from typing import Any

from frontierforge.bayes import failure_risk
from frontierforge.cellular import load_consensus
from frontierforge.neuromorphic import detect_bursts, lif_run
from frontierforge.photonic import photonic_classifier
from frontierforge.quantum import qaoa_maxcut
from frontierforge.reservoir import reservoir_forecast
from frontierforge.reversible import analyze_full_adder


class ValidationError(ValueError):
    """A request that is well-formed JSON but not a valid engine run."""


def _number(value: Any, spec: dict) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{spec['key']} must be a number")
    if not math.isfinite(value):
        raise ValidationError(f"{spec['key']} must be finite")
    if value < spec["min"] or value > spec["max"]:
        raise ValidationError(
            f"{spec['key']} must be between {spec['min']} and {spec['max']}")
    return float(value)


def coerce_params(engine: dict, raw: Any) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValidationError("params must be an object")
    specs = {spec["key"]: spec for spec in engine["params"]}
    unknown = sorted(set(raw) - set(specs))
    if unknown:
        raise ValidationError(f"unknown params: {', '.join(unknown)}")
    values = {}
    for spec in engine["params"]:
        key = spec["key"]
        value = raw.get(key, spec["default"])
        number = _number(value, spec)
        if spec["type"] == "int":
            if not number.is_integer():
                raise ValidationError(f"{key} must be an integer")
            values[key] = int(number)
        else:
            values[key] = number
    return values


def _pct(value: float, digits: int = 1) -> str:
    return f"{100.0 * value:.{digits}f}%"


def _metric(label: str, value: str, tone: str = "neutral") -> dict:
    return {"label": label, "value": value, "tone": tone}


def _bar(label: str, value: float, maximum: float) -> dict:
    return {"label": label, "value": round(float(value), 6),
            "max": round(float(maximum), 6)}


def _run_quantum(params: dict) -> dict:
    qubits = params["qubits"]
    edges = ([(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)] if qubits == 4
             else [(i, (i + 1) % qubits) for i in range(qubits)])
    result = qaoa_maxcut(qubits, edges, angle_steps=params["angle_steps"])
    return {
        "result": result,
        "summary": [
            _metric("Expected cut", f"{result['expected_cut']:.3f}", "good"),
            _metric("Best sampled cut", str(result["sampled_bitstring_cut"]), "good"),
            _metric("Qubits", str(result["qubits"]), "neutral"),
            _metric("Statevector", str(result["statevector_dimension"]), "neutral"),
        ],
        "bars": [
            _bar("Expected cut", result["expected_cut"], qubits),
            _bar("Sampled cut", result["sampled_bitstring_cut"], qubits),
            _bar("Edge count", len(edges), max(1, len(edges))),
        ],
        "insight": ("Exact statevector QAOA p=1 simulation. The cut and angles are "
                    "a small numerical experiment, not quantum-hardware evidence."),
    }


def _run_neuro(_params: dict) -> dict:
    stream = [0, 0, 0.2, 0.3, 0.9, 0, 0, 1.2, 0, 0.1, 0.8, 0.7, 0.9,
              0, 0, 0, 1.3]
    lif = lif_run(stream, threshold=1.0)
    bursts = detect_bursts(stream, window=4, threshold=3)
    return {
        "result": {"lif": lif, "burst_analysis": bursts},
        "summary": [
            _metric("Spikes", str(lif["spike_count"]), "good"),
            _metric("Burst windows", str(bursts["windows"]), "neutral"),
            _metric("Timesteps", str(lif["steps"]), "neutral"),
            _metric("Spike times", ", ".join(map(str, lif["spike_times"])) or "none", "neutral"),
        ],
        "bars": [
            _bar("Spikes", lif["spike_count"], max(1, lif["steps"])),
            _bar("Burst windows", bursts["windows"], max(1, lif["steps"])),
        ],
        "insight": ("Software LIF and burst detection on a fixed synthetic event "
                    "stream. Tune thresholds on representative data before use."),
    }


def _validate_risk(params: dict) -> None:
    if params["failures"] > params["trials"]:
        raise ValidationError("failures cannot exceed trials")


def _run_risk(params: dict) -> dict:
    result = failure_risk(params["failures"], params["trials"],
                          risk_threshold=params["threshold"])
    probability = result["probability_true_failure_rate_exceeds_threshold"]
    tone = "bad" if probability >= params["threshold"] else "good"
    return {
        "result": result,
        "summary": [
            _metric("Posterior mean", _pct(result["posterior_mean_failure_rate"]), "neutral"),
            _metric("P(rate > threshold)", _pct(probability), tone),
            _metric("Decision", result["decision"].replace("_", " "), tone),
            _metric("Evidence", f"{params['failures']}/{params['trials']}", "neutral"),
        ],
        "bars": [
            _bar("Posterior mean", result["posterior_mean_failure_rate"], 1.0),
            _bar("Risk threshold", params["threshold"], 1.0),
            _bar("P(rate > threshold)", probability, 1.0),
        ],
        "insight": ("Beta-Binomial decision support from synthetic test evidence. "
                    "It is not a guarantee of field reliability or certification."),
    }


def _run_photonic(params: dict) -> dict:
    result = photonic_classifier(params["ports"], params["per_class"],
                                 params["seed"], params["sweeps"])
    return {
        "result": result,
        "summary": [
            _metric("Test accuracy", _pct(result["test_accuracy"]), "good"),
            _metric("Intensity baseline",
                    _pct(result["baseline_intensity_nearest_centroid_accuracy"]), "neutral"),
            _metric("Mesh MZIs", str(result["mzis"]), "neutral"),
            _metric("Unitarity error", f"{result['mesh_unitarity_error']:.1e}", "good"),
        ],
        "bars": [
            _bar("Coherent mesh", result["test_accuracy"], 1.0),
            _bar("Intensity baseline",
                 result["baseline_intensity_nearest_centroid_accuracy"], 1.0),
        ],
        "insight": ("Deterministic coherent-interference simulation on phase-encoded "
                    "synthetic spectra. Photon-energy figures are heuristics, not device power."),
    }


def _run_cellular(params: dict) -> dict:
    result = load_consensus(params["size"], params["steps"],
                            params["noise"], params["seed"])
    consensus = "yes" if result["consensus_reached"] else "no"
    return {
        "result": result,
        "summary": [
            _metric("Final agreement", _pct(result["final_agreement"]), "good"),
            _metric("Initial agreement", _pct(result["initial_agreement"]), "neutral"),
            _metric("Consensus", consensus, "good" if result["consensus_reached"] else "warn"),
            _metric("Majority correct", "yes" if result["local_majority_correct"] else "no",
                    "good" if result["local_majority_correct"] else "bad"),
        ],
        "bars": [
            _bar("Initial", result["initial_agreement"], 1.0),
            _bar("Final", result["final_agreement"], 1.0),
            _bar("Global baseline",
                 result["centralized_global_mean_threshold_agreement"], 1.0),
        ],
        "insight": ("Local majority CA versus a global-mean threshold that assumes "
                    "every reading is collected centrally. This is an information-locality "
                    "comparison, not a speed claim."),
    }


def _run_reversible(params: dict) -> dict:
    result = analyze_full_adder(params["temperature"])
    passed = sum(1 for row in result["truth_table"] if row["pass"])
    per_bit = result["landauer"]["energy_per_erased_bit_joules"]
    return {
        "result": result,
        "summary": [
            _metric("Truth table", f"{passed}/8", "good" if result["truth_table_pass"] else "bad"),
            _metric("Bijective", "yes" if result["bijective"] else "no",
                    "good" if result["bijective"] else "bad"),
            _metric("Gates / depth", f"{result['gate_count']} / {result['circuit_depth']}",
                    "neutral"),
            _metric("Landauer per bit", f"{per_bit:.2e} J", "neutral"),
        ],
        "bars": [
            _bar("Truth table", passed, 8),
            _bar("Bijective", 1 if result["bijective"] else 0, 1),
            _bar("Inverse round trip", 1 if result["inverse_roundtrip_pass"] else 0, 1),
        ],
        "insight": ("Logical reversibility is exact in the simulator; garbage bits are "
                    "retained. Landauer values are theoretical lower bounds, not measured energy."),
    }


def _run_reservoir(params: dict) -> dict:
    result = reservoir_forecast(params["length"], params["units"], params["seed"])
    return {
        "result": result,
        "summary": [
            _metric("ESN NMSE", f"{result['esn_nmse']:.4f}", "good"),
            _metric("AR NMSE", f"{result['ar_nmse']:.4f}", "neutral"),
            _metric("Persistence NMSE", f"{result['persistence_nmse']:.4f}", "neutral"),
            _metric("Beats persistence", "yes" if result["esn_beats_persistence"] else "no",
                    "good" if result["esn_beats_persistence"] else "bad"),
        ],
        "bars": [
            _bar("ESN", result["esn_nmse"], max(1.0, result["persistence_nmse"])),
            _bar("AR(5)", result["ar_nmse"], max(1.0, result["persistence_nmse"])),
            _bar("Persistence", result["persistence_nmse"],
                 max(1.0, result["persistence_nmse"])),
        ],
        "insight": ("One-step-ahead held-out NMSE on one synthetic maintenance series; "
                    "lower is better. The ESN does not beat the AR baseline by default."),
        "bar_note": "Lower NMSE is better.",
    }


ENGINES = [
    {
        "id": "quantum",
        "name": "Quantum MaxCut",
        "category": "V1",
        "accent": "#a78bfa",
        "description": "Statevector QAOA p=1 on a small MaxCut graph with exact expectation.",
        "params": [
            {"key": "qubits", "label": "Qubits", "type": "int", "default": 4,
             "min": 2, "max": 8, "step": 1, "help": "Statevector memory grows as 2^n."},
            {"key": "angle_steps", "label": "Angle steps", "type": "int", "default": 9,
             "min": 3, "max": 40, "step": 1, "help": "Deterministic parameter grid size."},
        ],
        "run": _run_quantum,
    },
    {
        "id": "neuro",
        "name": "Neuromorphic Events",
        "category": "V1",
        "accent": "#38bdf8",
        "description": "Leaky-integrate-and-fire neuron and sliding-window burst detector.",
        "params": [],
        "run": _run_neuro,
    },
    {
        "id": "risk",
        "name": "Bayesian Release Risk",
        "category": "V1",
        "accent": "#fbbf24",
        "description": "Beta-Binomial posterior and tail probability from synthetic test evidence.",
        "params": [
            {"key": "failures", "label": "Failures", "type": "int", "default": 3,
             "min": 0, "max": 500, "step": 1, "help": "Observed failing trials."},
            {"key": "trials", "label": "Trials", "type": "int", "default": 40,
             "min": 1, "max": 5000, "step": 1, "help": "Total observed trials."},
            {"key": "threshold", "label": "Risk threshold", "type": "float", "default": 0.1,
             "min": 0.01, "max": 0.99, "step": 0.01, "help": "Failure-rate threshold."},
        ],
        "run": _run_risk,
        "validate": _validate_risk,
    },
    {
        "id": "photonic",
        "name": "Photonic MZI Mesh",
        "category": "V2",
        "accent": "#f472b6",
        "description": "Coherent optical classifier that separates phase-encoded synthetic spectra.",
        "params": [
            {"key": "ports", "label": "Ports", "type": "int", "default": 4,
             "min": 3, "max": 8, "step": 1, "help": "Waveguide ports in the mesh."},
            {"key": "per_class", "label": "Samples / class", "type": "int", "default": 30,
             "min": 4, "max": 80, "step": 1, "help": "Synthetic train and test samples."},
            {"key": "seed", "label": "Seed", "type": "int", "default": 7,
             "min": 0, "max": 999999, "step": 1, "help": "Deterministic noise seed."},
            {"key": "sweeps", "label": "Training sweeps", "type": "int", "default": 6,
             "min": 1, "max": 12, "step": 1, "help": "Coordinate-search passes."},
        ],
        "run": _run_photonic,
    },
    {
        "id": "cellular",
        "name": "Cellular Consensus",
        "category": "V2",
        "accent": "#34d399",
        "description": "Local-only 2D majority automaton for self-organising load consensus.",
        "params": [
            {"key": "size", "label": "Grid size", "type": "int", "default": 12,
             "min": 4, "max": 32, "step": 1, "help": "Square node grid dimension."},
            {"key": "steps", "label": "Steps", "type": "int", "default": 30,
             "min": 1, "max": 120, "step": 1, "help": "Automaton update steps."},
            {"key": "noise", "label": "Noise", "type": "float", "default": 0.15,
             "min": 0.0, "max": 1.0, "step": 0.01, "help": "Per-node flip probability."},
            {"key": "seed", "label": "Seed", "type": "int", "default": 11,
             "min": 0, "max": 999999, "step": 1, "help": "Deterministic initial state seed."},
        ],
        "run": _run_cellular,
    },
    {
        "id": "reversible",
        "name": "Reversible Logic",
        "category": "V2",
        "accent": "#fb923c",
        "description": "Reversible full adder with truth-table, bijectivity and Landauer checks.",
        "params": [
            {"key": "temperature", "label": "Temperature (K)", "type": "float",
             "default": 300.15, "min": 200.0, "max": 400.0, "step": 0.01,
             "help": "Landauer reference temperature."},
        ],
        "run": _run_reversible,
    },
    {
        "id": "reservoir",
        "name": "Reservoir Forecast",
        "category": "V2",
        "accent": "#60a5fa",
        "description": "Echo-state network versus AR(5) and persistence on a synthetic trace.",
        "params": [
            {"key": "length", "label": "Series length", "type": "int", "default": 300,
             "min": 80, "max": 600, "step": 20, "help": "Synthetic maintenance samples."},
            {"key": "units", "label": "Reservoir units", "type": "int", "default": 40,
             "min": 8, "max": 80, "step": 1, "help": "Fixed random recurrent units."},
            {"key": "seed", "label": "Seed", "type": "int", "default": 3,
             "min": 0, "max": 999999, "step": 1, "help": "Deterministic generator seed."},
        ],
        "run": _run_reservoir,
    },
]


def public_engines() -> list[dict]:
    return [{key: value for key, value in engine.items()
             if key not in ("run", "validate")} for engine in ENGINES]


def find_engine(engine_id: str) -> dict:
    for engine in ENGINES:
        if engine["id"] == engine_id:
            return engine
    raise ValidationError(f"unknown engine: {engine_id}")


def run_engine(engine_id: str, raw_params: Any) -> dict:
    if not isinstance(engine_id, str) or not engine_id:
        raise ValidationError("engine must be a non-empty string")
    engine = find_engine(engine_id)
    params = coerce_params(engine, raw_params)
    check = engine.get("validate")
    if check:
        check(params)
    bundle = engine["run"](params)
    return {
        "ok": True,
        "engine": engine["id"],
        "name": engine["name"],
        "category": engine["category"],
        "params": params,
        "summary": bundle["summary"],
        "bars": bundle["bars"],
        "bar_note": bundle.get("bar_note", ""),
        "insight": bundle["insight"],
        "result": bundle["result"],
    }
