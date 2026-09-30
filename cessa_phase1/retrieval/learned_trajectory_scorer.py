
from __future__ import annotations

import hashlib
import os
import pickle
import re
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer


TOKEN_RE = re.compile(r"[a-z0-9]+")


def _hash_text(x: str) -> str:
    return hashlib.md5(str(x or "").encode("utf-8", errors="ignore")).hexdigest()


def _clean(x: Any) -> str:
    return re.sub(r"\s+", " ", str(x or "")).strip()


def _tokens(x: str) -> set[str]:
    return set(TOKEN_RE.findall(str(x or "").lower()))


def _jaccard(a: str, b: str) -> float:
    aa, bb = _tokens(a), _tokens(b)
    if not aa or not bb:
        return 0.0
    return len(aa & bb) / max(1, len(aa | bb))


def _contains_title(question: str, title: str) -> float:
    q = _clean(question).lower()
    t = _clean(title).lower()
    if not q or not t:
        return 0.0
    return 1.0 if t in q else 0.0


def _cosine_np(a: np.ndarray | None, b: np.ndarray | None) -> float:
    if a is None or b is None:
        return 0.0
    return float(np.dot(a, b))


_RECOVER_SENTENCE_TRANSFORMER_MODEL_CACHE_V1: dict[str, SentenceTransformer] = {}


class _SentenceTransformerEncoder:
    def __init__(self, model_dir: str):
        self.model_dir = str(model_dir)

        # Reuse the heavy SentenceTransformer model across scorer instances.
        # This is important for hop-aware scoring, where first-hop and later-hop
        # scorers may otherwise load the same BGE model repeatedly.
        if self.model_dir not in _RECOVER_SENTENCE_TRANSFORMER_MODEL_CACHE_V1:
            _RECOVER_SENTENCE_TRANSFORMER_MODEL_CACHE_V1[self.model_dir] = SentenceTransformer(self.model_dir)

        self.model = _RECOVER_SENTENCE_TRANSFORMER_MODEL_CACHE_V1[self.model_dir]
        self._cache: dict[str, np.ndarray] = {}

    def encode_one(self, text: str) -> np.ndarray:
        text = _clean(text)
        key = _hash_text(text)

        if key in self._cache:
            return self._cache[key]

        arr = self.model.encode(
            [text],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )[0].astype("float32")

        self._cache[key] = arr

        if len(self._cache) > 50000:
            self._cache.clear()

        return arr


class LearnedTrajectoryScorer:
    """
    Universal learned trajectory scorer.

    Supports:
      v1 artifact:
        model_dir, scaler, classifier, numeric_feature_names

      v2 artifact:
        model, feature_names, embedder_path

    v2 is the official-train scorer trained from:
      reports/learned_scorer/trajectory_scorer_v2_official_train/
    """

    def __init__(self, scorer_path: str):
        self.scorer_path = str(scorer_path)

        with Path(scorer_path).open("rb") as f:
            self.artifact = pickle.load(f)

        self.mode = self._detect_mode(self.artifact)

        if self.mode == "v2":
            self.model = self.artifact["model"]
            self.feature_names = list(self.artifact["feature_names"])
            self.model_dir = str(self.artifact.get("embedder_path", "models/bge-large-en-v1.5"))
            self.encoder = _SentenceTransformerEncoder(self.model_dir)

        elif self.mode == "v1":
            self.model_dir = str(self.artifact["model_dir"])
            self.numeric_feature_names = list(self.artifact["numeric_feature_names"])
            self.scaler = self.artifact["scaler"]
            self.classifier = self.artifact["classifier"]
            self.encoder = _SentenceTransformerEncoder(self.model_dir)

        else:
            raise RuntimeError(f"Unsupported learned trajectory scorer artifact: {scorer_path}")

        self._score_cache: dict[str, float] = {}

    @staticmethod
    def _detect_mode(artifact: dict) -> str:
        if isinstance(artifact, dict) and "model" in artifact and "feature_names" in artifact:
            return "v2"
        if isinstance(artifact, dict) and "classifier" in artifact and "scaler" in artifact:
            return "v1"
        return "unknown"

    def _cache_key(
        self,
        *,
        question: str,
        support_units_text: str,
        candidate_title: str,
        candidate_text: str,
        current_evidence_text: str,
        current_doc_ids: list[str],
        features: dict[str, float],
        current_size: int,
        candidate_pool_size: int,
        num_support_units: int,
    ) -> str:
        base = "\n".join([
            self.mode,
            _clean(question),
            _clean(support_units_text),
            _clean(candidate_title),
            _clean(candidate_text)[:1600],
            _clean(current_evidence_text)[:1600],
            " ".join(_clean(x) for x in current_doc_ids),
            str(current_size),
            str(candidate_pool_size),
            str(num_support_units),
            str(round(float(features.get("aligner_max", 0.0) or 0.0), 4)),
            str(round(float(features.get("aligner_mean", 0.0) or 0.0), 4)),
        ])
        return _hash_text(base)

    def _features_v2(
        self,
        *,
        question: str,
        candidate_title: str,
        candidate_text: str,
        current_evidence_text: str,
        features: dict[str, float],
        current_size: int,
        candidate_pool_size: int,
        num_support_units: int,
    ) -> np.ndarray:
        q = _clean(question)
        cur = _clean(current_evidence_text)
        title = _clean(candidate_title)
        cand = _clean(f"{candidate_title}. {candidate_text}")

        qv = self.encoder.encode_one(q)
        curv = self.encoder.encode_one(cur) if cur else None
        candv = self.encoder.encode_one(cand)
        titlev = self.encoder.encode_one(title) if title else None

        f = dict(features or {})

        step_idx = float(f.get("step_idx", current_size) or 0.0)
        n_selected = float(f.get("n_selected", current_size) or 0.0)
        n_gold_total = float(f.get("n_gold_total", num_support_units) or 0.0)
        n_missing = float(f.get("n_missing", max(n_gold_total - n_selected, 0.0)) or 0.0)
        cand_pool = float(f.get("candidate_pool_size", candidate_pool_size) or 0.0)
        source_index = float(f.get("candidate_source_index", f.get("rank", 0.0)) or 0.0)

        vals = {
            "cos_q_cand": _cosine_np(qv, candv),
            "cos_cur_cand": _cosine_np(curv, candv),
            "cos_q_title": _cosine_np(qv, titlev),
            "cos_cur_title": _cosine_np(curv, titlev),
            "jac_q_cand": _jaccard(q, cand),
            "jac_cur_cand": _jaccard(cur, cand),
            "title_in_question": _contains_title(q, title),
            "step_idx": step_idx / 5.0,
            "n_selected": n_selected / 5.0,
            "n_missing": n_missing / 5.0,
            "n_gold_total": n_gold_total / 5.0,
            "candidate_pool_size": cand_pool / 25.0,
            "candidate_source_index": source_index / 25.0,
            "candidate_text_len_1k": len(cand) / 1000.0,
            "current_text_len_1k": len(cur) / 1000.0,
            "question_len_1k": len(q) / 1000.0,
        }

        return np.array(
            [float(vals.get(name, 0.0) or 0.0) for name in self.feature_names],
            dtype="float32",
        ).reshape(1, -1)

    def _features_v1(
        self,
        *,
        question: str,
        support_units_text: str,
        candidate_title: str,
        candidate_text: str,
        current_doc_ids: list[str],
        features: dict[str, float],
        current_size: int,
        candidate_pool_size: int,
        num_support_units: int,
    ) -> np.ndarray:
        q_text = _clean(question)
        su_text = _clean(support_units_text)
        cand_text = _clean(f"{candidate_title}. {candidate_text}")
        cur_text = _clean(" ".join(str(x) for x in current_doc_ids))

        q_emb = self.encoder.encode_one(q_text)
        su_emb = self.encoder.encode_one(su_text)
        cand_emb = self.encoder.encode_one(cand_text)
        cur_emb = self.encoder.encode_one(cur_text) if cur_text else None

        dense = np.array([
            _cosine_np(q_emb, cand_emb),
            _cosine_np(su_emb, cand_emb),
            _cosine_np(cur_emb, cand_emb),
            _cosine_np(q_emb, su_emb),
        ], dtype="float32")

        f = dict(features or {})
        f["current_size"] = float(current_size or 0)
        f["candidate_pool_size"] = float(candidate_pool_size or 0)
        f["num_support_units"] = float(num_support_units or 0)

        numeric = np.array(
            [float(f.get(k, 0.0) or 0.0) for k in self.numeric_feature_names],
            dtype="float32",
        )

        return np.concatenate([dense, numeric], axis=0).reshape(1, -1)

    def score(
        self,
        *,
        question: str,
        support_units_text: str,
        candidate_title: str,
        candidate_text: str,
        features: dict[str, float],
        current_doc_ids: list[str] | None = None,
        current_evidence_text: str | None = None,
        current_size: int = 0,
        candidate_pool_size: int = 0,
        num_support_units: int = 0,
    ) -> float:
        current_doc_ids = current_doc_ids or []

        if current_evidence_text is None:
            current_evidence_text = " ".join(str(x) for x in current_doc_ids)

        key = self._cache_key(
            question=question,
            support_units_text=support_units_text,
            candidate_title=candidate_title,
            candidate_text=candidate_text,
            current_evidence_text=current_evidence_text,
            current_doc_ids=current_doc_ids,
            features=features or {},
            current_size=current_size,
            candidate_pool_size=candidate_pool_size,
            num_support_units=num_support_units,
        )

        if key in self._score_cache:
            return self._score_cache[key]

        if self.mode == "v2":
            X = self._features_v2(
                question=question,
                support_units_text=support_units_text,
                candidate_title=candidate_title,
                candidate_text=candidate_text,
                current_evidence_text=current_evidence_text,
                current_doc_ids=current_doc_ids,
                features=features or {},
                current_size=current_size,
                candidate_pool_size=candidate_pool_size,
                num_support_units=num_support_units,
            )
            prob = float(self.model.predict_proba(X)[0, 1])

        else:
            X = self._features_v1(
                question=question,
                support_units_text=support_units_text,
                candidate_title=candidate_title,
                candidate_text=candidate_text,
                current_doc_ids=current_doc_ids,
                features=features or {},
                current_size=current_size,
                candidate_pool_size=candidate_pool_size,
                num_support_units=num_support_units,
            )
            Xs = self.scaler.transform(X)
            prob = float(self.classifier.predict_proba(Xs)[0, 1])

        prob = max(0.0, min(1.0, prob))

        self._score_cache[key] = prob
        if len(self._score_cache) > 50000:
            self._score_cache.clear()

        return prob


_GLOBAL_SCORER: LearnedTrajectoryScorer | None = None


def get_global_trajectory_scorer() -> LearnedTrajectoryScorer:
    global _GLOBAL_SCORER

    path = os.environ.get("RECOVER_LEARNED_TRAJ_SCORER_PATH", "").strip()
    if not path:
        raise RuntimeError("RECOVER_LEARNED_TRAJ_SCORER_PATH is not set.")

    if _GLOBAL_SCORER is None or _GLOBAL_SCORER.scorer_path != path:
        _GLOBAL_SCORER = LearnedTrajectoryScorer(path)

    return _GLOBAL_SCORER


def sanitize_role(role: str) -> str:
    return "rolemax_" + re.sub(r"[^a-zA-Z0-9_]+", "_", str(role or "unknown").lower())


# --- RECOVER hop-aware trajectory scorer router v1 ---
# Optional runtime router for first-hop vs later-hop trajectory scorers.
#
# Enable with:
#   RECOVER_LEARNED_TRAJ_HOP_AWARE=1
#
# Required:
#   RECOVER_LEARNED_TRAJ_FIRST_HOP_SCORER_PATH=...
#   RECOVER_LEARNED_TRAJ_LATER_HOP_SCORER_PATH=...
#
# Important:
#   trajectory_scorer_v2.pkl is a dict artifact.
#   LearnedTrajectoryScorer(path) is the runtime wrapper that provides .score().

try:
    _RECOVER_ORIG_GET_GLOBAL_TRAJECTORY_SCORER_HOPAWARE_V1
except NameError:
    _RECOVER_ORIG_GET_GLOBAL_TRAJECTORY_SCORER_HOPAWARE_V1 = get_global_trajectory_scorer
    _RECOVER_HOPAWARE_TRAJ_CACHE_V1 = {}

    class _RecoverHopAwareTrajectoryScorerV1:
        def __init__(self, first_path: str, later_path: str):
            self.first_path = str(first_path)
            self.later_path = str(later_path)

            self.first = LearnedTrajectoryScorer(self.first_path)
            self.later = LearnedTrajectoryScorer(self.later_path)

            self.version = "trajectory_scorer_v2_hopaware_v1_runtime_router"

        def _infer_current_size(self, args, kwargs) -> int:
            # Most reliable signal from constraint_scorer.
            val = kwargs.get("current_size", None)
            if val is not None:
                try:
                    return int(val)
                except Exception:
                    pass

            # Sometimes these are inside features.
            features = kwargs.get("features", None)
            if isinstance(features, dict):
                for key in ("n_selected", "step_idx", "current_size"):
                    if key in features and features[key] is not None:
                        try:
                            return int(float(features[key]))
                        except Exception:
                            pass

            # Current doc ids are another strong signal.
            current_doc_ids = kwargs.get("current_doc_ids", None)
            if current_doc_ids is not None:
                try:
                    return len(current_doc_ids)
                except Exception:
                    pass

            # Current evidence text fallback.
            cur_text = kwargs.get("current_evidence_text", "")
            if isinstance(cur_text, str) and cur_text.strip():
                return 1

            # Positional dict/object fallback.
            for obj in args:
                if isinstance(obj, dict):
                    for key in ("current_size", "n_selected", "step_idx"):
                        if key in obj and obj[key] is not None:
                            try:
                                return int(float(obj[key]))
                            except Exception:
                                pass
                    ids = obj.get("current_doc_ids", None)
                    if ids is not None:
                        try:
                            return len(ids)
                        except Exception:
                            pass
                else:
                    for key in ("current_size", "n_selected", "step_idx"):
                        val = getattr(obj, key, None)
                        if val is not None:
                            try:
                                return int(float(val))
                            except Exception:
                                pass
                    ids = getattr(obj, "current_doc_ids", None)
                    if ids is not None:
                        try:
                            return len(ids)
                        except Exception:
                            pass

            return 0

        def score(self, *args, **kwargs):
            current_size = self._infer_current_size(args, kwargs)
            scorer = self.first if current_size <= 0 else self.later
            return scorer.score(*args, **kwargs)

        def routing_summary(self):
            return {
                "version": self.version,
                "first_path": self.first_path,
                "later_path": self.later_path,
                "first_type": str(type(self.first)),
                "later_type": str(type(self.later)),
            }

        def __getattr__(self, name):
            # Delegate metadata access to later first, then first.
            if hasattr(self.later, name):
                return getattr(self.later, name)
            if hasattr(self.first, name):
                return getattr(self.first, name)
            raise AttributeError(name)

    def get_global_trajectory_scorer():
        enabled = os.environ.get("RECOVER_LEARNED_TRAJ_HOP_AWARE", "0").lower() in {
            "1", "true", "yes", "on"
        }

        if not enabled:
            return _RECOVER_ORIG_GET_GLOBAL_TRAJECTORY_SCORER_HOPAWARE_V1()

        first_path = os.environ.get("RECOVER_LEARNED_TRAJ_FIRST_HOP_SCORER_PATH", "").strip()
        later_path = os.environ.get("RECOVER_LEARNED_TRAJ_LATER_HOP_SCORER_PATH", "").strip()

        if not first_path or not later_path:
            return _RECOVER_ORIG_GET_GLOBAL_TRAJECTORY_SCORER_HOPAWARE_V1()

        key = (first_path, later_path)

        if key not in _RECOVER_HOPAWARE_TRAJ_CACHE_V1:
            _RECOVER_HOPAWARE_TRAJ_CACHE_V1[key] = _RecoverHopAwareTrajectoryScorerV1(
                first_path=first_path,
                later_path=later_path,
            )

        return _RECOVER_HOPAWARE_TRAJ_CACHE_V1[key]
# --- end RECOVER hop-aware trajectory scorer router v1 ---



# -------------------------------------------------------------------------
# RECOVER question-aware v2 feature patch
# -------------------------------------------------------------------------
# This extends v2 artifacts without breaking old v2 artifacts.
# Old artifacts have old feature_names, so extra vals are ignored.
# New question-aware artifacts include these feature_names and use them.
# -------------------------------------------------------------------------

try:
    _RECOVER_QA_FEATURE_PATCH_V1
except NameError:
    _RECOVER_QA_FEATURE_PATCH_V1 = True

    def _recover_any_substring_v1(text: str, phrases: list[str]) -> float:
        low = _clean(text).lower()
        return 1.0 if any(p in low for p in phrases) else 0.0

    def _recover_starts_v1(text: str, prefix: str) -> float:
        return 1.0 if _clean(text).lower().startswith(prefix + " ") else 0.0

    def _recover_current_title_features_v1(
        *,
        candidate_title: str,
        candidate_text: str,
        current_evidence_text: str,
        current_doc_ids: list[str],
    ) -> dict[str, float]:
        title = _clean(candidate_title).lower()
        cand = _clean(f"{candidate_title}. {candidate_text}").lower()
        cur = _clean(current_evidence_text).lower()
        cur_titles = [_clean(x).lower() for x in (current_doc_ids or []) if _clean(x)]

        cur_titles_text = " ".join(cur_titles)

        candidate_title_in_current_titles = 0.0
        if title and any(title == t for t in cur_titles):
            candidate_title_in_current_titles = 1.0

        candidate_title_in_current_text = 0.0
        if title and cur and title in cur:
            candidate_title_in_current_text = 1.0

        current_title_in_candidate_text = 0.0
        for t in cur_titles:
            if t and t in cand:
                current_title_in_candidate_text = 1.0
                break

        return {
            "current_title_count_5": len(cur_titles) / 5.0,
            "current_titles_text_len_1k": len(cur_titles_text) / 1000.0,
            "candidate_title_in_current_titles": candidate_title_in_current_titles,
            "candidate_title_in_current_text": candidate_title_in_current_text,
            "current_title_in_candidate_text": current_title_in_candidate_text,
            "jac_current_titles_candidate_title": _jaccard(cur_titles_text, title),
        }

    def _recover_question_aware_vals_v1(
        *,
        question: str,
        support_units_text: str,
        candidate_title: str,
        candidate_text: str,
        current_evidence_text: str,
        current_doc_ids: list[str],
    ) -> dict[str, float]:
        q = _clean(question)
        su = _clean(support_units_text)
        title = _clean(candidate_title)
        cand = _clean(f"{candidate_title}. {candidate_text}")

        comparison_cues = [
            "which", "older", "younger", "earlier", "later", "first", "last",
            "higher", "lower", "same", "both", "more", "less", "before", "after",
        ]
        bridge_cues = [
            " of ", " whose ", " who ", " that ", " which ", " located in ",
            "born in", "died in", "director of", "author of", "producer of",
            "owner of", "member of", "part of", "spouse of", "father of",
            "mother of", "child of", "grandfather of", "grandmother of",
        ]
        family_cues = [
            "father", "mother", "spouse", "wife", "husband", "child",
            "grandfather", "grandmother", "paternal", "maternal",
        ]
        film_cues = [
            "film", "movie", "director", "producer", "screenwriter", "actor",
            "actress", "voiced", "starring",
        ]
        location_cues = [
            "where", "located", "born", "birthplace", "headquartered",
            "county", "city", "country", "province", "borough", "place of death",
        ]
        temporal_cues = [
            "when", "year", "date", "during", "earlier", "later", "first",
            "before", "after", "timeframe",
        ]
        numeric_cues = [
            "how many", "how much", "population", "number", "ratio", "average",
            "temperature", "seat", "capacity",
        ]

        vals = {
            "q_starts_who": _recover_starts_v1(q, "who"),
            "q_starts_what": _recover_starts_v1(q, "what"),
            "q_starts_where": _recover_starts_v1(q, "where"),
            "q_starts_when": _recover_starts_v1(q, "when"),
            "q_starts_which": _recover_starts_v1(q, "which"),
            "q_starts_how": _recover_starts_v1(q, "how"),
            "q_starts_why": _recover_starts_v1(q, "why"),
            "q_yes_no": 1.0 if _clean(q).lower().startswith(
                ("are ", "is ", "was ", "were ", "do ", "does ", "did ")
            ) else 0.0,
            "q_has_comparison_cue": _recover_any_substring_v1(q, comparison_cues),
            "q_has_bridge_cue": _recover_any_substring_v1(" " + q + " ", bridge_cues),
            "q_has_family_relation": _recover_any_substring_v1(q, family_cues),
            "q_has_film_relation": _recover_any_substring_v1(q, film_cues),
            "q_has_location_relation": _recover_any_substring_v1(q, location_cues),
            "q_has_temporal_relation": _recover_any_substring_v1(q, temporal_cues),
            "q_has_numeric_relation": _recover_any_substring_v1(q, numeric_cues),
            "q_token_len_50": len(_tokens(q)) / 50.0,
            "support_units_len_1k": len(su) / 1000.0,
            "jac_su_cand": _jaccard(su, cand),
            "jac_su_title": _jaccard(su, title),
            "title_in_support_units": _contains_title(su, title),
            "jac_question_candidate_title_only": _jaccard(q, title),
            "jac_support_units_candidate_title_only": _jaccard(su, title),
        }

        vals.update(
            _recover_current_title_features_v1(
                candidate_title=candidate_title,
                candidate_text=candidate_text,
                current_evidence_text=current_evidence_text,
                current_doc_ids=current_doc_ids,
            )
        )

        return vals

    def _recover_features_v2_question_aware_v1(
        self,
        *,
        question: str,
        support_units_text: str = "",
        candidate_title: str,
        candidate_text: str,
        current_evidence_text: str,
        current_doc_ids: list[str] | None = None,
        features: dict[str, float],
        current_size: int,
        candidate_pool_size: int,
        num_support_units: int,
    ) -> np.ndarray:
        current_doc_ids = current_doc_ids or []

        q = _clean(question)
        su = _clean(support_units_text)
        cur = _clean(current_evidence_text)
        title = _clean(candidate_title)
        cand = _clean(f"{candidate_title}. {candidate_text}")

        qv = self.encoder.encode_one(q)
        suv = self.encoder.encode_one(su) if su else None
        curv = self.encoder.encode_one(cur) if cur else None
        candv = self.encoder.encode_one(cand)
        titlev = self.encoder.encode_one(title) if title else None

        f = dict(features or {})

        step_idx = float(f.get("step_idx", current_size) or 0.0)
        n_selected = float(f.get("n_selected", current_size) or 0.0)
        n_gold_total = float(f.get("n_gold_total", num_support_units) or 0.0)
        n_missing = float(f.get("n_missing", max(n_gold_total - n_selected, 0.0)) or 0.0)
        cand_pool = float(f.get("candidate_pool_size", candidate_pool_size) or 0.0)
        source_index = float(f.get("candidate_source_index", f.get("rank", 0.0)) or 0.0)

        vals = {
            "cos_q_cand": _cosine_np(qv, candv),
            "cos_cur_cand": _cosine_np(curv, candv),
            "cos_q_title": _cosine_np(qv, titlev),
            "cos_cur_title": _cosine_np(curv, titlev),
            "cos_su_cand": _cosine_np(suv, candv),
            "cos_su_title": _cosine_np(suv, titlev),

            "jac_q_cand": _jaccard(q, cand),
            "jac_cur_cand": _jaccard(cur, cand),
            "title_in_question": _contains_title(q, title),

            "step_idx": step_idx / 5.0,
            "n_selected": n_selected / 5.0,
            "n_missing": n_missing / 5.0,
            "n_gold_total": n_gold_total / 5.0,
            "candidate_pool_size": cand_pool / 25.0,
            "candidate_source_index": source_index / 25.0,
            "candidate_text_len_1k": len(cand) / 1000.0,
            "current_text_len_1k": len(cur) / 1000.0,
            "question_len_1k": len(q) / 1000.0,
        }

        vals.update(
            _recover_question_aware_vals_v1(
                question=q,
                support_units_text=su,
                candidate_title=title,
                candidate_text=candidate_text,
                current_evidence_text=cur,
                current_doc_ids=current_doc_ids,
            )
        )

        return np.array(
            [float(vals.get(name, 0.0) or 0.0) for name in self.feature_names],
            dtype="float32",
        ).reshape(1, -1)

    LearnedTrajectoryScorer._features_v2 = _recover_features_v2_question_aware_v1
# --- end RECOVER question-aware v2 feature patch ---
