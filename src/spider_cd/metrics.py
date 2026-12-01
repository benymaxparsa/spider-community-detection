"""Evaluation metrics for a partition given as a mapping {node: community id}.

Supervised metrics (need ground truth): NMI, ARI, pairwise precision, recall
and F1. Structural metrics (need only the graph): modularity, average
conductance and weighted average Geodesic Distance Modularity (wGDM).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Dict, Hashable, Optional

import networkx as nx
import numpy as np
from scipy.sparse.csgraph import shortest_path

Partition = Dict[Hashable, int]

__all__ = ["nmi", "ari", "pairwise_scores", "modularity", "conductance",
           "gdm", "wgdm", "evaluate"]


def _groups(partition: Partition, nodes=None):
    groups = defaultdict(set)
    for u, c in partition.items():
        if nodes is None or u in nodes:
            groups[c].add(u)
    return list(groups.values())


def _contingency(detected: Partition, truth: Partition):
    common = detected.keys() & truth.keys()
    pairs = Counter((detected[u], truth[u]) for u in common)
    a = Counter(detected[u] for u in common)
    b = Counter(truth[u] for u in common)
    return len(common), pairs, a, b


def nmi(detected: Partition, truth: Partition) -> float:
    """Normalized mutual information with the arithmetic-mean normalization."""
    n, pairs, a, b = _contingency(detected, truth)
    if n == 0:
        return 0.0
    mi = sum(nij / n * math.log(nij * n / (a[i] * b[j])) for (i, j), nij in pairs.items())
    h_a = -sum(x / n * math.log(x / n) for x in a.values())
    h_b = -sum(x / n * math.log(x / n) for x in b.values())
    if h_a == 0 or h_b == 0:
        return 0.0
    return max(0.0, min(1.0, 2 * mi / (h_a + h_b)))


def _comb2(x: int) -> int:
    return x * (x - 1) // 2


def ari(detected: Partition, truth: Partition) -> float:
    """Adjusted Rand index (Hubert and Arabie)."""
    n, pairs, a, b = _contingency(detected, truth)
    if n < 2:
        return 1.0
    index = sum(_comb2(x) for x in pairs.values())
    sum_a = sum(_comb2(x) for x in a.values())
    sum_b = sum(_comb2(x) for x in b.values())
    expected = sum_a * sum_b / _comb2(n)
    max_index = (sum_a + sum_b) / 2
    if max_index == expected:  # the two partitions are trivial and identical
        return 1.0
    return (index - expected) / (max_index - expected)


def pairwise_scores(detected: Partition, truth: Partition):
    """Pairwise precision, recall and F1.

    A node pair is a positive if the two nodes share a community. Precision is
    the share of detected pairs that are also ground-truth pairs.
    """
    _, pairs, a, b = _contingency(detected, truth)
    tp = sum(_comb2(x) for x in pairs.values())
    det = sum(_comb2(x) for x in a.values())
    gt = sum(_comb2(x) for x in b.values())
    precision = tp / det if det else 0.0
    recall = tp / gt if gt else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def modularity(G: nx.Graph, partition: Partition) -> float:
    """Newman modularity, unweighted.

    A self-loop adds 1 to A_ii, as in the code that made the published results.
    """
    m = G.number_of_edges()
    if m == 0:
        return 0.0
    q = 0.0
    for S in _groups(partition, G):
        a_sum = sum(1 for u in S for v in G.neighbors(u) if v in S)  # sum of A_ij inside S
        vol = sum(d for _, d in G.degree(S))
        q += a_sum - vol * vol / (2 * m)
    return q / (2 * m)


def conductance(G: nx.Graph, partition: Partition) -> float:
    """Average conductance cut(S) / vol(S) over communities. Lower is better."""
    values = []
    for S in _groups(partition, G):
        vol = sum(d for _, d in G.degree(S))
        cut = sum(1 for u in S for v in G.neighbors(u) if v not in S)
        if vol > 0:
            values.append(cut / vol)
    return float(np.mean(values)) if values else 0.0


def _geodesic_sum(G: nx.Graph, nodes) -> float:
    """Sum of hop distances over all node pairs inside G[nodes]. Unreachable pairs are skipped."""
    A = nx.to_scipy_sparse_array(G.subgraph(nodes), weight=None, format="csr")
    D = shortest_path(A, directed=False, unweighted=True)
    return float(D[np.isfinite(D)].sum() / 2)


def gdm(G: nx.Graph, nodes) -> float:
    """Geodesic Distance Modularity of one community.

    GDM(S) = X(S) / NGD(S). X(S) = E_in / (E_in + 4 E_out) measures separation.
    NGD(S) puts the sum of internal hop distances on a scale from its minimum
    (a clique) to its maximum (a path). GDM is prior work of the Harutyunyan lab.
    """
    nodes = list(nodes)
    s = len(nodes)
    if s <= 1 or s >= len(G):
        return 0.0
    e_in = G.subgraph(nodes).size()
    e_out = sum(1 for _ in nx.edge_boundary(G, nodes))
    x = e_in / (4 * e_out + e_in) if (4 * e_out + e_in) > 0 else 0.0
    gd_min = s * (s - 1) / 2
    gd_max = (s ** 3 - s) / 6
    ngd = (_geodesic_sum(G, nodes) - (gd_min - 1)) / (gd_max - (gd_min - 1))
    return x / ngd if ngd != 0 else 0.0


def wgdm(G: nx.Graph, partition: Partition) -> float:
    """Weighted average GDM over communities with two or more nodes.

    Each community GDM is divided by the largest community GDM, so the value
    is in [0, 1], and weighted by community size.
    """
    scored = [(len(S), gdm(G, S)) for S in _groups(partition) if len(S) > 1]
    max_gdm = max((g for _, g in scored), default=0.0)
    total = sum(size for size, _ in scored)
    if max_gdm <= 0 or total == 0:
        return 0.0
    return sum(size * g / max_gdm for size, g in scored) / total


def evaluate(G: nx.Graph, detected: Partition, truth: Optional[Partition] = None,
             with_wgdm: bool = False) -> Dict[str, float]:
    """Compute all metrics. Supervised metrics need truth; wGDM is optional because it is slow."""
    out = {
        "communities": len(set(detected.values())),
        "modularity": modularity(G, detected),
        "conductance": conductance(G, detected),
    }
    if truth is not None:
        precision, recall, f1 = pairwise_scores(detected, truth)
        out.update(nmi=nmi(detected, truth), ari=ari(detected, truth),
                   precision=precision, recall=recall, f1=f1)
    if with_wgdm:
        out["wgdm"] = wgdm(G, detected)
    return out
