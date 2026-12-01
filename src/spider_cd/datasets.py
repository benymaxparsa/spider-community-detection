"""Loaders for the nine real-world networks of the Spider paper.

Each dataset folder in data/ has two files:

* nodes.tsv: one line for each node, "node<TAB>label", in graph order.
* edges.tsv: one line for each edge, "u<TAB>v<TAB>weight", in an order that
  gives each node the same neighbor order as in the paper experiments.

The order is important: Spider visits nodes and neighbors in graph order, so a
different order can give a different (equally valid) partition. The weight is
the number of contacts or links. Spider and the metrics ignore it.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Tuple

import networkx as nx

__all__ = ["DATASETS", "load", "data_dir"]

#: Dataset key -> display name, in the order of the paper tables.
DATASETS = {
    "karate": "Karate Club",
    "high-school": "High School",
    "primary-school": "Primary School",
    "polblogs": "Political Blogs",
    "citeseer": "CiteSeer",
    "cora": "Cora",
    "wikischools": "Wiki Schools",
    "dblp": "DBLP",
    "amazon": "Amazon",
}


def data_dir() -> Path:
    """Folder with the datasets: $SPIDER_DATA, else data/ in the repository."""
    env = os.environ.get("SPIDER_DATA")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "data"


def load(name: str, root=None) -> Tuple[nx.Graph, Dict[int, int]]:
    """Load a dataset. Returns (graph, ground truth {node: label}).

    root is the folder that contains the dataset folders (default: data_dir()).
    """
    if name not in DATASETS:
        raise KeyError(f"unknown dataset {name!r}; choose from {', '.join(DATASETS)}")
    if name == "karate":
        G = nx.karate_club_graph()
        return G, {u: int(G.nodes[u]["club"] == "Mr. Hi") for u in G}

    folder = Path(root or data_dir()) / name
    if not (folder / "edges.tsv").exists():
        raise FileNotFoundError(f"{folder / 'edges.tsv'} not found; set SPIDER_DATA to the data folder")

    G = nx.Graph()
    labels = {}
    with open(folder / "nodes.tsv") as f:
        for line in f:
            node, label = line.rstrip("\n").split("\t")
            G.add_node(int(node))
            if label:
                labels[int(node)] = int(label)
    with open(folder / "edges.tsv") as f:
        for line in f:
            u, v, w = line.split("\t")
            G.add_edge(int(u), int(v), contact=int(w))
    return G, labels
