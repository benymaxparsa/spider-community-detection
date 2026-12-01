import networkx as nx
import pytest

from spider_cd import SpiderCommunityDetection, nmi, spider


def two_cliques():
    G = nx.disjoint_union(nx.complete_graph(8), nx.complete_graph(8))
    G.add_edge(0, 8)
    return G


def test_every_node_gets_one_community():
    G = nx.karate_club_graph()
    part = spider(G, seed=1)
    assert set(part) == set(G)


def test_same_seed_gives_same_partition():
    G = nx.les_miserables_graph()
    assert spider(G, seed=7) == spider(G, seed=7)


def test_finds_planted_communities():
    G = two_cliques()
    part = spider(G, seed=0)
    truth = {u: int(u >= 8) for u in G}
    assert nmi(part, truth) == pytest.approx(1.0)


def test_does_not_change_the_input_graph():
    G = two_cliques()
    G.add_edge(3, 3)
    before = sorted(G.edges())
    spider(G, seed=0)
    assert sorted(G.edges()) == before


def test_mixed_node_labels():
    G = nx.relabel_nodes(two_cliques(), lambda u: f"n{u}" if u % 2 else u)  # ints and strings
    assert set(spider(G, seed=0)) == set(G)


def test_string_node_labels():
    G = nx.relabel_nodes(two_cliques(), lambda u: f"n{u:02d}")
    part = spider(G, seed=0)
    assert set(part) == set(G)
    assert len(set(part.values())) == 2


@pytest.mark.parametrize("G", [nx.Graph(), nx.empty_graph(5), nx.path_graph(2)])
def test_small_and_empty_graphs(G):
    part = spider(G, seed=0)
    assert set(part) == set(G)


def test_isolated_nodes_get_their_own_community():
    G = two_cliques()
    G.add_nodes_from([100, 101])
    part = spider(G, seed=0)
    assert part[100] != part[101]
    assert all(part[100] != part[u] for u in G if u != 100)


def test_directed_graph_is_rejected():
    with pytest.raises(ValueError):
        SpiderCommunityDetection(nx.DiGraph([(0, 1)]))
