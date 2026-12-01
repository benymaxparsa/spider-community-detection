"""Baseline methods of the paper comparison, with one interface: f(G, seed) -> {node: community}.

Louvain needs python-louvain, Leiden needs igraph and leidenalg, Infomap needs
infomap. Install them with: pip install -e ".[experiments]"
"""

from __future__ import annotations

from typing import Dict, Hashable, Optional

import networkx as nx

Partition = Dict[Hashable, int]

__all__ = ["louvain", "leiden", "infomap", "cnm", "label_propagation", "BASELINES"]


def _from_sets(communities) -> Partition:
    return {u: cid for cid, S in enumerate(communities) for u in S}


def louvain(G: nx.Graph, seed: Optional[int] = None) -> Partition:
    import community as community_louvain  # python-louvain
    return community_louvain.best_partition(G, resolution=1.0, random_state=seed)


def leiden(G: nx.Graph, seed: Optional[int] = None) -> Partition:
    import igraph as ig
    import leidenalg
    nodes = list(G)
    index = {u: i for i, u in enumerate(nodes)}
    H = ig.Graph(n=len(nodes), edges=[(index[u], index[v]) for u, v in G.edges()], directed=False)
    part = leidenalg.find_partition(H, leidenalg.RBConfigurationVertexPartition,
                                    resolution_parameter=1.0, seed=seed)
    return {nodes[i]: cid for cid, members in enumerate(part) for i in members}


def infomap(G: nx.Graph, seed: Optional[int] = None) -> Partition:
    from infomap import Infomap
    im = Infomap(silent=True, num_trials=10, seed=seed if seed else 123)
    nodes = list(G)
    index = {u: i for i, u in enumerate(nodes)}
    for u, v in G.edges():
        im.add_link(index[u], index[v])
    im.run()
    return {nodes[node.node_id]: node.module_id for node in im.tree if node.is_leaf}


def cnm(G: nx.Graph, seed: Optional[int] = None) -> Partition:
    """Clauset-Newman-Moore greedy modularity. Deterministic, so seed is not used."""
    return _from_sets(nx.community.greedy_modularity_communities(G, resolution=1.0))


def label_propagation(G: nx.Graph, seed: Optional[int] = None) -> Partition:
    """Semi-synchronous label propagation (NetworkX). Deterministic, so seed is not used."""
    return _from_sets(nx.community.label_propagation_communities(G))


BASELINES = {
    "Louvain": louvain,
    "Leiden": leiden,
    "Infomap": infomap,
    "CNM": cnm,
    "LabelProp": label_propagation,
}
