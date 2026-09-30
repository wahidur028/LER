from __future__ import annotations

import hashlib
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np


SCHEMA_VERSION = "recover.selector_harm_gate.official_dual_branch.v2"
EXPECTED_FEATURE_NAMES = [
    "current_score",
    "selected_score",
    "score_margin_vs_current",
    "pool_size",
    "current_doc_count",
    "selected_doc_count",
    "doc_count_delta",
    "removed_doc_count",
    "added_doc_count",
    "overlap_doc_count",
    "absolute_doc_change",
    "overlap_jaccard",
    "current_retention_ratio",
    "selected_novelty_ratio",
]


@dataclass(frozen=True)
class GateDecision:
    considered: bool
    accepted_neural: bool
    decision: str
    risk: float | None
    threshold: float | None
    feature_values: dict[str, float]
    artifact_sha256: str | None
    feature_set: str | None


_RUNTIME_CACHE: dict[tuple[str, str], "OfficialDualBranchHarmGateRuntimeV2"] = {}


def _env_on(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


def feature_values_from_audit(audit: dict[str, Any]) -> dict[str, float]:
    current_keys = tuple(str(x) for x in (audit.get("current_doc_ids") or []))
    selected_keys = tuple(str(x) for x in (audit.get("selected_doc_ids") or []))

    current = set(current_keys)
    selected = set(selected_keys)
    overlap = current & selected
    union = current | selected

    current_score_raw = audit.get("current_score")
    selected_score_raw = audit.get("selected_score")

    if current_score_raw is None or selected_score_raw is None:
        raise RuntimeError("Official harm gate requires current and selected neural scores.")

    current_score = float(current_score_raw)
    selected_score = float(selected_score_raw)
    margin = selected_score - current_score

    values = {
        "current_score": current_score,
        "selected_score": selected_score,
        "score_margin_vs_current": margin,
        "pool_size": float(audit.get("pool_size", 0) or 0),
        "current_doc_count": float(len(current)),
        "selected_doc_count": float(len(selected)),
        "doc_count_delta": float(len(selected) - len(current)),
        "removed_doc_count": float(len(current - selected)),
        "added_doc_count": float(len(selected - current)),
        "overlap_doc_count": float(len(overlap)),
        "absolute_doc_change": float(len(current - selected) + len(selected - current)),
        "overlap_jaccard": float(len(overlap) / len(union)) if union else 1.0,
        "current_retention_ratio": float(len(overlap) / len(current)) if current else 1.0,
        "selected_novelty_ratio": float(len(selected - current) / len(selected)) if selected else 0.0,
    }

    for name, value in values.items():
        if not math.isfinite(float(value)):
            raise RuntimeError(f"Non-finite official harm-gate feature {name}={value!r}")

    return values


class OfficialDualBranchHarmGateRuntimeV2:
    """Frozen answer-harm gate trained on official same-run dual-branch pairs.

    The persisted sklearn pipeline is validated and its fitted scaler/logistic
    parameters are extracted. Runtime risk is then computed directly. This
    avoids hidden feature reordering and guarantees that the live gate uses the
    exact 14-feature ordering recorded in the training artifact.
    """

    def __init__(self, artifact_path: str | Path, expected_sha256: str = "") -> None:
        self.artifact_path = Path(artifact_path).resolve()
        if not self.artifact_path.is_file():
            raise FileNotFoundError(self.artifact_path)

        self.artifact_sha256 = _sha256(self.artifact_path)
        expected = str(expected_sha256 or "").strip().lower()
        if expected and self.artifact_sha256.lower() != expected:
            raise RuntimeError(
                "Official harm-gate artifact hash mismatch: "
                f"expected={expected} actual={self.artifact_sha256}"
            )

        artifact = joblib.load(self.artifact_path)
        if not isinstance(artifact, dict):
            raise RuntimeError("Official harm-gate artifact must be a dictionary.")
        if artifact.get("schema_version") != SCHEMA_VERSION:
            raise RuntimeError(
                "Unexpected official harm-gate schema: "
                f"{artifact.get('schema_version')!r}"
            )
        if list(artifact.get("feature_names") or []) != EXPECTED_FEATURE_NAMES:
            raise RuntimeError("Official harm-gate feature order does not match training.")
        if artifact.get("target_name") != "answer_harm":
            raise RuntimeError("Official harm gate was not trained for answer_harm.")
        if artifact.get("same_run_dual_branch") is not True:
            raise RuntimeError("Official harm-gate artifact lacks same-run provenance.")
        if artifact.get("dev300_used_for_training") is not False:
            raise RuntimeError("Dev300 was used for official harm-gate training.")
        if artifact.get("dev300_used_for_threshold_selection") is not False:
            raise RuntimeError("Dev300 was used for official harm-gate threshold selection.")

        threshold = float(artifact.get("threshold"))
        if not math.isfinite(threshold) or not (0.0 <= threshold <= 1.0):
            raise RuntimeError(f"Invalid official harm-gate threshold: {threshold}")

        pipeline = artifact.get("model")
        named_steps = getattr(pipeline, "named_steps", {})
        if list(named_steps.keys()) != ["imputer", "scaler", "model"]:
            raise RuntimeError(
                "Unexpected official harm-gate model pipeline: "
                f"{list(named_steps.keys())}"
            )

        imputer = named_steps["imputer"]
        scaler = named_steps["scaler"]
        estimator = named_steps["model"]

        indicator_features = np.asarray(
            getattr(getattr(imputer, "indicator_", None), "features_", []),
            dtype=np.int64,
        )
        if indicator_features.size != 0:
            raise RuntimeError(
                "Official harm-gate training unexpectedly created missing-value indicators."
            )

        self.feature_names = list(EXPECTED_FEATURE_NAMES)
        self.threshold = threshold
        self.feature_set = str(artifact.get("feature_set") or "")
        self.scaler_mean = np.asarray(scaler.mean_, dtype=np.float64).reshape(-1)
        self.scaler_scale = np.asarray(scaler.scale_, dtype=np.float64).reshape(-1)
        self.coef = np.asarray(estimator.coef_, dtype=np.float64).reshape(-1)
        self.intercept = float(np.asarray(estimator.intercept_, dtype=np.float64).reshape(-1)[0])

        n = len(self.feature_names)
        for name, array in {
            "scaler_mean": self.scaler_mean,
            "scaler_scale": self.scaler_scale,
            "coef": self.coef,
        }.items():
            if array.shape != (n,):
                raise RuntimeError(f"Official harm-gate {name} shape mismatch: {array.shape}")
            if not np.isfinite(array).all():
                raise RuntimeError(f"Official harm-gate {name} contains non-finite values.")
        if (self.scaler_scale <= 0).any():
            raise RuntimeError("Official harm-gate scaler has non-positive scale.")
        if not math.isfinite(self.intercept):
            raise RuntimeError("Official harm-gate intercept is non-finite.")

    def predict_risk(self, values: dict[str, float]) -> float:
        if list(values.keys()) != self.feature_names:
            ordered = {name: float(values[name]) for name in self.feature_names}
        else:
            ordered = values

        vector = np.asarray(
            [float(ordered[name]) for name in self.feature_names],
            dtype=np.float64,
        )
        if vector.shape != (len(self.feature_names),):
            raise RuntimeError("Official harm-gate feature vector has wrong shape.")
        if not np.isfinite(vector).all():
            raise RuntimeError("Official harm-gate feature vector is non-finite.")

        standardized = (vector - self.scaler_mean) / self.scaler_scale
        logit = float(np.dot(standardized, self.coef) + self.intercept)
        risk = _sigmoid(logit)
        if not math.isfinite(risk):
            raise RuntimeError("Official harm-gate risk is non-finite.")
        return risk

    def decide(self, audit: dict[str, Any]) -> GateDecision:
        raw_changed = bool(audit.get("changed", False))
        current_ids = tuple(audit.get("current_doc_ids") or [])
        selected_ids = tuple(audit.get("selected_doc_ids") or [])

        if not raw_changed or current_ids == selected_ids:
            return GateDecision(
                considered=False,
                accepted_neural=False,
                decision="inactive_no_raw_change",
                risk=None,
                threshold=self.threshold,
                feature_values={},
                artifact_sha256=self.artifact_sha256,
                feature_set=self.feature_set,
            )

        if audit.get("current_score") is None or audit.get("selected_score") is None:
            return GateDecision(
                considered=False,
                accepted_neural=False,
                decision="inactive_missing_score_keep_current",
                risk=None,
                threshold=self.threshold,
                feature_values={},
                artifact_sha256=self.artifact_sha256,
                feature_set=self.feature_set,
            )

        values = feature_values_from_audit(audit)
        risk = self.predict_risk(values)
        accepted = bool(risk <= self.threshold)
        return GateDecision(
            considered=True,
            accepted_neural=accepted,
            decision="accept_neural" if accepted else "reject_keep_current",
            risk=risk,
            threshold=self.threshold,
            feature_values=values,
            artifact_sha256=self.artifact_sha256,
            feature_set=self.feature_set,
        )


def official_harm_gate_enabled() -> bool:
    return _env_on("RECOVER_OFFICIAL_SELECTOR_HARM_GATE", "0")


def get_official_harm_gate_runtime() -> OfficialDualBranchHarmGateRuntimeV2:
    artifact_path = os.environ.get(
        "RECOVER_OFFICIAL_SELECTOR_HARM_GATE_ARTIFACT",
        "reports/selector_gate_official_dual_branch_v2/"
        "selector_harm_gate_official_dual_branch_v2.joblib",
    )
    expected_sha256 = os.environ.get(
        "RECOVER_OFFICIAL_SELECTOR_HARM_GATE_EXPECTED_SHA256",
        "",
    )
    key = (str(Path(artifact_path).resolve()), expected_sha256.strip().lower())
    if key not in _RUNTIME_CACHE:
        _RUNTIME_CACHE[key] = OfficialDualBranchHarmGateRuntimeV2(
            artifact_path=artifact_path,
            expected_sha256=expected_sha256,
        )
    return _RUNTIME_CACHE[key]


def apply_official_harm_gate(
    *,
    current_state: Any,
    neural_state: Any,
    audit: dict[str, Any],
) -> tuple[Any, dict[str, Any]]:
    """Return the state accepted by the frozen gate and an enriched audit."""

    enriched = dict(audit)
    raw_changed = bool(enriched.get("changed", False))
    enriched["raw_neural_changed"] = raw_changed
    enriched["raw_neural_selected_doc_ids"] = list(
        enriched.get("selected_doc_ids") or []
    )

    fail_closed = _env_on(
        "RECOVER_OFFICIAL_SELECTOR_HARM_GATE_FAIL_CLOSED",
        "1",
    )

    try:
        gate = get_official_harm_gate_runtime()
        decision = gate.decide(enriched)
    except Exception as exc:
        if fail_closed:
            raise
        decision = GateDecision(
            considered=False,
            accepted_neural=False,
            decision="gate_error_keep_current",
            risk=None,
            threshold=None,
            feature_values={},
            artifact_sha256=None,
            feature_set=None,
        )
        enriched["official_gate_error"] = f"{type(exc).__name__}: {exc}"

    final_state = neural_state if decision.accepted_neural else current_state
    applied_ids = (
        list(enriched.get("selected_doc_ids") or [])
        if decision.accepted_neural
        else list(enriched.get("current_doc_ids") or [])
    )

    enriched.update(
        {
            "official_gate_enabled": True,
            "official_gate_considered": bool(decision.considered),
            "official_gate_accepted_neural": bool(decision.accepted_neural),
            "official_gate_decision": decision.decision,
            "official_gate_risk": decision.risk,
            "official_gate_threshold": decision.threshold,
            "official_gate_feature_set": decision.feature_set,
            "official_gate_artifact_sha256": decision.artifact_sha256,
            "official_gate_feature_values": decision.feature_values,
            "applied_doc_ids": applied_ids,
            # Existing downstream notes should describe the state that was
            # actually applied, not the raw neural proposal.
            "changed": bool(decision.accepted_neural and raw_changed),
        }
    )

    final_state.notes = dict(getattr(final_state, "notes", None) or {})
    final_state.notes.update(
        {
            "official_selector_harm_gate_enabled": True,
            "official_selector_harm_gate_considered": bool(decision.considered),
            "official_selector_harm_gate_accepted_neural": bool(
                decision.accepted_neural
            ),
            "official_selector_harm_gate_decision": decision.decision,
            "official_selector_harm_gate_risk": decision.risk,
            "official_selector_harm_gate_threshold": decision.threshold,
            "official_selector_harm_gate_artifact_sha256": decision.artifact_sha256,
            "official_selector_raw_neural_changed": raw_changed,
        }
    )

    return final_state, enriched
