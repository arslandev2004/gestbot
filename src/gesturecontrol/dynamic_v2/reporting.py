"""Comparison tables and plots from experiment RESULTS (EXPERIMENTAL; produces no results itself).

Input: a folder with `fold_metrics.csv` (one row per condition x model x held-out participant)
and `run.json` stating the plan hash. The reporter refuses a folder whose run.json does not
quote the current `experiment.plan()` hash, refuses missing or empty files, and never invents
a number: a cell with no rows is reported as missing.

fold_metrics.csv columns: condition, model, fold_participant, n_test, accuracy, balanced_accuracy,
macro_f1, latency_ms, background_false_activation_rate (empty when no background windows)
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from gesturecontrol.dynamic_v2 import evaluation as ev
from gesturecontrol.dynamic_v2 import experiment as ex

FOLD_COLUMNS = ["condition", "model", "fold_participant", "n_test", "accuracy", "balanced_accuracy",
                "macro_f1", "latency_ms", "background_false_activation_rate"]
PER_CLASS_COLUMNS = ["condition", "model", "class", "precision", "recall", "f1", "support"]
METRICS = ("macro_f1", "accuracy", "balanced_accuracy", "latency_ms", "background_false_activation_rate")


class ResultsError(ValueError):
    pass


def template_header(columns: list[str]) -> str:
    return ",".join(columns) + "\n"


def load_folds(folder: Path) -> list[dict]:
    folder = Path(folder)
    run = folder / "run.json"
    table = folder / "fold_metrics.csv"
    if not run.is_file() or not table.is_file():
        raise ResultsError("run.json and fold_metrics.csv are both required")
    meta = json.loads(run.read_text(encoding="utf-8"))
    if meta.get("plan_hash") != ex.plan()["plan_hash"]:
        raise ResultsError("run.json plan_hash does not match the current experiment plan")
    with table.open(newline="", encoding="utf-8") as h:
        reader = csv.DictReader(h)
        if reader.fieldnames != FOLD_COLUMNS:
            raise ResultsError(f"fold_metrics.csv columns must be {FOLD_COLUMNS}")
        rows = list(reader)
    if not rows:
        raise ResultsError("fold_metrics.csv has no rows")
    for r in rows:
        if r["condition"] not in ex.conditions() or r["model"] not in ex.MODELS:
            raise ResultsError(f"unknown condition/model: {r['condition']}/{r['model']}")
        for k in FOLD_COLUMNS[2:]:
            r[k] = float(r[k]) if r[k] != "" else float("nan")
    return rows


def cell_values(rows: list[dict], condition: str, model: str, metric: str) -> tuple[np.ndarray, np.ndarray]:
    sel = [r for r in rows if r["condition"] == condition and r["model"] == model]
    sel.sort(key=lambda r: r["fold_participant"])
    return (np.array([r["fold_participant"] for r in sel], float), np.array([r[metric] for r in sel], float))


def summary_table(rows: list[dict], metric: str = "macro_f1", n_boot: int = 2000, seed: int = 0) -> list[dict]:
    """Per condition x model: folds, mean, sd and a participant-bootstrap 95% interval (NaN when absent)."""
    out = []
    rng = np.random.default_rng(seed)
    for c in ex.conditions():
        for m in ex.MODELS:
            _, v = cell_values(rows, c, m, metric)
            v = v[np.isfinite(v)]
            if not len(v):
                out.append({"condition": c, "model": m, "metric": metric, "folds": 0, "mean": float("nan"),
                            "sd": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")})
                continue
            draws = rng.choice(v, size=(n_boot, len(v)), replace=True).mean(axis=1)
            out.append({"condition": c, "model": m, "metric": metric, "folds": int(len(v)),
                        "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if len(v) > 1 else float("nan"),
                        "ci_low": float(np.percentile(draws, 2.5)), "ci_high": float(np.percentile(draws, 97.5))})
    return out


def paired_table(rows: list[dict], metric: str = "macro_f1", n_boot: int = 2000) -> list[dict]:
    """The planned comparisons (B-A, B-C, B-D), per model, paired by held-out participant."""
    out = []
    for name, (b, a) in ex.plan()["comparisons"].items():
        for m in ex.MODELS:
            pa, va = cell_values(rows, a, m, metric)
            pb, vb = cell_values(rows, b, m, metric)
            common = sorted(set(pa) & set(pb))
            if not common:
                out.append({"comparison": name, "model": m, "metric": metric, "participants": 0})
                continue
            ia = [list(pa).index(p) for p in common]
            ib = [list(pb).index(p) for p in common]
            r = ev.paired_participant_bootstrap(common, va[ia], vb[ib], n=n_boot)
            out.append({"comparison": name, "model": m, "metric": metric, **r})
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; outputs are never overwritten")
    if not rows:
        raise ResultsError("nothing to write")
    with path.open("x", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def markdown(rows: list[dict], digits: int = 3) -> str:
    cols = list(rows[0])
    fmt = lambda v: f"{v:.{digits}f}" if isinstance(v, float) else str(v)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    lines += ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def plot_summary(rows: list[dict], path: Path, metric: str = "macro_f1") -> None:
    """Per-participant points and mean +- bootstrap interval for every condition x model."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; outputs are never overwritten")
    table = {(r["condition"], r["model"]): r for r in summary_table(rows, metric)}
    models = list(ex.MODELS)
    colors = {"A": "#8a8f98", "B": "#2a6fb0", "C": "#c8651b", "D": "#3b8f5a"}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    width = 0.19
    for k, c in enumerate(ex.conditions()):
        for i, m in enumerate(models):
            x = i + (k - 1.5) * width
            _, v = cell_values(rows, c, m, metric)
            ax.scatter(np.full(len(v), x), v, s=10, color=colors[c], alpha=0.35, linewidths=0)
            t = table[(c, m)]
            if t["folds"]:
                ax.errorbar(x, t["mean"], yerr=[[t["mean"] - t["ci_low"]], [t["ci_high"] - t["mean"]]],
                            fmt="o", color=colors[c], capsize=3, label=f"{c} {ex.conditions()[c].label}" if i == 0 else None)
    ax.set_xticks(range(len(models)), models)
    ax.set_ylabel(metric)
    ax.set_title(f"{metric} per held-out participant (points) and mean with 95% interval")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_differences(paired: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; outputs are never overwritten")
    rows = [r for r in paired if r.get("participants")]
    if not rows:
        raise ResultsError("no paired comparisons to plot")
    fig, ax = plt.subplots(figsize=(7, 0.45 * len(rows) + 1.5))
    for i, r in enumerate(rows):
        ax.errorbar(r["mean_difference"], i, xerr=[[r["mean_difference"] - r["ci_low"]], [r["ci_high"] - r["mean_difference"]]],
                    fmt="o", color="#2a6fb0" if r["ci_excludes_zero"] else "#8a8f98", capsize=3)
    ax.axvline(0, color="#444", lw=0.8)
    ax.set_yticks(range(len(rows)), [f"{r['comparison']} / {r['model']}" for r in rows])
    ax.set_xlabel(f"difference in {rows[0]['metric']} (first minus second), paired by participant")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
