"""Reproduce the comparison table of the Spider paper (Table: performance comparison).

Runs Spider and the five baselines on the nine real-world networks with seed 42,
writes results/real_datasets.csv and results/real_datasets.md, and compares
each value with experiments/paper_results.csv. The script fails if a Spider
result differs. Leiden and Infomap results depend on the library version.

Usage:
    python experiments/reproduce_paper.py                  # all datasets, all methods
    python experiments/reproduce_paper.py karate cora      # some datasets
    python experiments/reproduce_paper.py --spider-only    # Spider only (no optional packages)
    python experiments/reproduce_paper.py --wgdm           # also compute Spider wGDM
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

from spider_cd import evaluate, spider
from spider_cd.datasets import DATASETS, load

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "experiments" / "paper_results.csv"
METRICS = ["nmi", "ari", "f1", "modularity", "conductance"]
SEED = 42
TOLERANCE = 1e-6


def reference_values():
    with open(REFERENCE) as f:
        return {(r["dataset"], r["method"]): r for r in csv.DictReader(f)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("datasets", nargs="*", default=list(DATASETS),
                        metavar="dataset", help=f"one or more of: {', '.join(DATASETS)}")
    parser.add_argument("--spider-only", action="store_true", help="do not run the baselines")
    parser.add_argument("--wgdm", action="store_true", help="also compute wGDM for Spider (slow on large graphs)")
    parser.add_argument("--out", type=Path, default=ROOT / "results", help="output folder")
    args = parser.parse_args(argv)
    unknown = [d for d in args.datasets if d not in DATASETS]
    if unknown:
        parser.error(f"unknown dataset(s): {', '.join(unknown)}")

    methods = {"Spider": lambda G, seed: spider(G, seed=seed)}
    if not args.spider_only:
        from spider_cd.baselines import BASELINES
        methods.update(BASELINES)

    ref = reference_values()
    rows, mismatches = [], []
    baseline_diffs = 0
    for name in args.datasets:
        G, truth = load(name)
        print(f"\n{DATASETS[name]}: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
        for method, run in methods.items():
            start = time.perf_counter()
            detected = run(G, SEED)
            seconds = time.perf_counter() - start
            scores = evaluate(G, detected, truth, with_wgdm=args.wgdm and method == "Spider")
            row = {"dataset": name, "method": method, **{k: scores[k] for k in METRICS},
                   "communities": scores["communities"], "seconds": round(seconds, 3)}
            if "wgdm" in scores:
                row["wgdm"] = scores["wgdm"]
            rows.append(row)

            expected = ref.get((name, method))
            bad = [k for k in METRICS if expected and abs(scores[k] - float(expected[k])) > TOLERANCE]
            if not expected:
                status = "no reference"
            elif not bad:
                status = "matches paper"
            elif method == "Spider":
                status = "MISMATCH " + ", ".join(bad)
                mismatches.append((name, method, bad))
            else:  # baseline output depends on the library version
                status = "differs from paper (see requirements-paper.txt)"
                baseline_diffs += 1
            print(f"  {method:<10} NMI {scores['nmi']:.3f}  ARI {scores['ari']:.3f}  F1 {scores['f1']:.3f}  "
                  f"Q {scores['modularity']:.3f}  cond {scores['conductance']:.3f}  "
                  f"k={scores['communities']:<4} {seconds:7.2f}s  {status}")

    args.out.mkdir(parents=True, exist_ok=True)
    fields = ["dataset", "method", *METRICS, "communities", "seconds"] + (["wgdm"] if args.wgdm else [])
    with open(args.out / "real_datasets.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, restval="")
        writer.writeheader()
        writer.writerows(rows)
    write_markdown(rows, args.out / "real_datasets.md")

    print(f"\nWrote {args.out / 'real_datasets.csv'} and {args.out / 'real_datasets.md'}")
    if baseline_diffs:
        print(f"{baseline_diffs} baseline result(s) differ from the paper. Install requirements-paper.txt "
              "to get the library versions of the paper.")
    if mismatches:
        print(f"{len(mismatches)} Spider result(s) differ from the paper: {mismatches}")
        return 1
    print("All Spider results match the paper.")
    return 0


def write_markdown(rows, path):
    methods = list(dict.fromkeys(r["method"] for r in rows))
    lines = ["| Dataset | Metric | " + " | ".join(methods) + " |",
             "|---|---|" + "---:|" * len(methods)]
    for name in dict.fromkeys(r["dataset"] for r in rows):
        by_method = {r["method"]: r for r in rows if r["dataset"] == name}
        for metric in METRICS:
            values = [by_method[m][metric] for m in methods]
            best = min(values) if metric == "conductance" else max(values)
            cells = [f"**{v:.3f}**" if len(values) > 1 and v == best else f"{v:.3f}" for v in values]
            label = DATASETS[name] if metric == METRICS[0] else ""
            lines.append(f"| {label} | {metric.upper() if metric in ('nmi', 'ari', 'f1') else metric.capitalize()} | "
                         + " | ".join(cells) + " |")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
