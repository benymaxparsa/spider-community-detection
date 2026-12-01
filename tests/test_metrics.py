import itertools
import random

import networkx as nx
import pytest

from spider_cd.metrics import ari, conductance, gdm, modularity, nmi, pairwise_scores, wgdm


def random_partitions(n=60, k1=4, k2=6, seed=0):
    rng = random.Random(seed)
    return {u: rng.randrange(k1) for u in range(n)}, {u: rng.randrange(k2) for u in range(n)}


def test_nmi_and_ari_match_scikit_learn():
    metrics = pytest.importorskip("sklearn.metrics")
    a, b = random_partitions()
    nodes = sorted(a)
    x, y = [a[u] for u in nodes], [b[u] for u in nodes]
    assert nmi(a, b) == pytest.approx(metrics.normalized_mutual_info_score(y, x))
    assert ari(a, b) == pytest.approx(metrics.adjusted_rand_score(y, x))


def test_pairwise_scores_match_brute_force():
    a, b = random_partitions(n=30)
    pairs = list(itertools.combinations(a, 2))
    det = {p for p in pairs if a[p[0]] == a[p[1]]}
    gt = {p for p in pairs if b[p[0]] == b[p[1]]}
    precision, recall, f1 = pairwise_scores(a, b)
    assert precision == pytest.approx(len(det & gt) / len(det))
    assert recall == pytest.approx(len(det & gt) / len(gt))
    assert f1 == pytest.approx(2 * precision * recall / (precision + recall))


def test_identical_partitions_score_one():
    a, _ = random_partitions()
    assert nmi(a, a) == pytest.approx(1.0)
    assert ari(a, a) == pytest.approx(1.0)
    assert pairwise_scores(a, a)[2] == pytest.approx(1.0)


def test_modularity_matches_networkx():
    G = nx.karate_club_graph()
    part = {u: int(G.nodes[u]["club"] == "Mr. Hi") for u in G}
    sets = [{u for u in G if part[u] == c} for c in (0, 1)]
    assert modularity(G, part) == pytest.approx(nx.community.modularity(G, sets, weight=None))


def test_conductance_of_two_cliques():
    G = nx.disjoint_union(nx.complete_graph(4), nx.complete_graph(4))
    G.add_edge(0, 4)
    part = {u: int(u >= 4) for u in G}
    assert conductance(G, part) == pytest.approx(1 / 13)  # 1 cut edge, volume 12 + 1


def test_gdm_and_wgdm():
    G = nx.disjoint_union(nx.complete_graph(5), nx.path_graph(5))
    G.add_edge(0, 5)
    part = {u: int(u >= 5) for u in G}
    assert gdm(G, range(5)) > gdm(G, range(5, 10)) > 0  # a clique is more compact than a path
    value = wgdm(G, part)
    assert 0 < value <= 1
    reordered = dict(sorted(part.items(), key=lambda kv: -kv[1]))
    assert wgdm(G, reordered) == pytest.approx(value)  # independent of community order
