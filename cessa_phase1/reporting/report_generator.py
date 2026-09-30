from __future__ import annotations

from pathlib import Path
import csv


_METHOD_DISPLAY_MAP = {
    "CESSA_Core": "CARE_Core",
    "CESSA_Core_Theme": "CARE_Core_Theme",
    "CESSA_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "CARE_Core": "CARE_Core",
    "CARE_Core_Theme": "CARE_Core_Theme",
    "CARE_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "Iterative_Hybrid": "Iterative_Hybrid",
    "Beam_Retrieval": "Beam_Retrieval",
}


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _normalize_method_labels(rows: list[dict]) -> list[dict]:
    out = []
    for row in rows:
        new_row = dict(row)
        method = str(new_row.get("method", ""))
        new_row["method"] = _METHOD_DISPLAY_MAP.get(method, method)
        out.append(new_row)
    return out


def _markdown_table(rows: list[dict], columns: list[str]) -> str:
    if not rows:
        return "_No data available._"

    lines = []
    lines.append("| " + " | ".join(columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")

    for row in rows:
        vals = []
        for c in columns:
            vals.append(str(row.get(c, "")))
        lines.append("| " + " | ".join(vals) + " |")

    return "\n".join(lines)


def _section(title: str, body: str) -> str:
    return f"## {title}\n{body}\n"


def generate_report(output_dir: str | Path, output_path: str | Path) -> Path:
    output_dir = Path(output_dir)
    output_path = Path(output_path)

    retrieval_summary = _normalize_method_labels(_read_csv(output_dir / "retrieval_summary.csv"))
    retrieval_error_summary = _normalize_method_labels(_read_csv(output_dir / "retrieval_error_summary.csv"))
    end2end_summary = _normalize_method_labels(_read_csv(output_dir / "end2end_summary.csv"))
    warmstart_summary = _read_csv(output_dir / "warmstart_summary.csv")
    answer_error_summary = _normalize_method_labels(_read_csv(output_dir / "answer_error_summary.csv"))

    report_parts = ["# FINAL REPORT\n"]

    main_cols = [
        "dataset",
        "method",
        "ndcg_cut_5",
        "ndcg_cut_10",
        "recip_rank",
        "recall_5",
        "recall_10",
        "P_5",
        "P_10",
        "hit_rate_5",
        "hit_rate_10",
        "map_cut_10",
    ]
    report_parts.append(
        _section(
            "Main Retrieval Metrics",
            _markdown_table(retrieval_summary, main_cols),
        )
    )

    support_cols = [
        "dataset",
        "method",
        "support_hit",
        "support_recall",
        "support_precision",
        "exact_support_set",
        "avg_evidence_set_size",
    ]
    report_parts.append(
        _section(
            "Support-Document Diagnostics",
            _markdown_table(retrieval_summary, support_cols),
        )
    )

    care_cols = [
        "dataset",
        "method",
        "coverage",
        "must_cover_rate",
        "feasible_rate",
        "bridge_score",
        "theme_score",
        "episodic_score",
        "redundancy_score",
    ]
    report_parts.append(
        _section(
            "CARE Diagnostic Metrics",
            _markdown_table(retrieval_summary, care_cols),
        )
    )

    if end2end_summary:
        end_cols = [
            "dataset",
            "method",
            "em",
            "f1",
            "support_consistency",
            "coverage",
            "feasible_rate",
        ]
        report_parts.append(
            _section(
                "End-to-End Summary",
                _markdown_table(end2end_summary, end_cols),
            )
        )

    if warmstart_summary:
        warm_cols = [
            "dataset",
            "coverage_gain",
            "feasible_gain",
            "support_recall_gain",
            "em_gain",
            "f1_gain",
        ]
        report_parts.append(
            _section(
                "Warm-Start Summary",
                _markdown_table(warmstart_summary, warm_cols),
            )
        )

    if retrieval_error_summary:
        err_cols = ["dataset", "method", "error_type", "count"]
        report_parts.append(
            _section(
                "Retrieval Error Summary",
                _markdown_table(retrieval_error_summary, err_cols),
            )
        )

    if answer_error_summary:
        ans_err_cols = ["dataset", "method", "error_type", "count"]
        report_parts.append(
            _section(
                "Answer Error Summary",
                _markdown_table(answer_error_summary, ans_err_cols),
            )
        )

    output_path.write_text("\n".join(report_parts), encoding="utf-8")
    return output_path