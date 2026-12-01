"""Spider must give the published numbers. Larger datasets run in experiments/reproduce_paper.py."""
import csv
from pathlib import Path

import pytest

from spider_cd import evaluate, spider
from spider_cd.datasets import DATASETS, load

REFERENCE = Path(__file__).resolve().parents[1] / "experiments" / "paper_results.csv"
with open(REFERENCE) as f:
    PAPER = {(r["dataset"], r["method"]): r for r in csv.DictReader(f)}

SIZES = {  # nodes, edges, ground-truth classes
    "karate": (34, 78, 2), "high-school": (327, 5818, 9), "primary-school": (242, 8317, 11),
    "polblogs": (1222, 16717, 2), "citeseer": (2110, 3668, 6), "cora": (2485, 5069, 7),
    "wikischools": (4403, 100382, 16), "dblp": (3762, 17587, 193), "amazon": (8035, 183663, 195),
}


@pytest.mark.parametrize("name", list(DATASETS))
def test_dataset_sizes(name):
    G, truth = load(name)
    assert (G.number_of_nodes(), G.number_of_edges(), len(set(truth.values()))) == SIZES[name]
    assert set(truth) == set(G)


@pytest.mark.parametrize("name", ["karate", "high-school", "primary-school", "citeseer", "cora"])
def test_spider_reproduces_paper(name):
    G, truth = load(name)
    scores = evaluate(G, spider(G, seed=42), truth)
    expected = PAPER[(name, "Spider")]
    for metric in ("nmi", "ari", "f1", "modularity", "conductance"):
        assert scores[metric] == pytest.approx(float(expected[metric]), abs=1e-6), metric
    assert scores["communities"] == int(expected["communities"])
