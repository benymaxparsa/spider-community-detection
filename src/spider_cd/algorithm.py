"""Spider community detection.

Reference: H. A. Harutyunyan and P. Kamalipour, "Spider Community Detection:
Seeded Geodesic Expansion with Modularity-Guided Refinement and Greedy Merge
Matching", Computers 15(2):83, 2026. https://doi.org/10.3390/computers15020083

The algorithm has two phases:

1. Spider growth. Pick a seed node with a high structural score that is far
   from the previous seeds. Grow a community from the seed with a
   depth-bounded breadth-first search. A tiered rule accepts each candidate
   from its modularity gain, its share of edges into the community and the
   triangles that it closes. Do this again until all nodes have a community.
2. Refinement. Attach the remaining nodes, move nodes with Louvain-style
   local moves, merge pairs of communities with a greedy matching on positive
   modularity gain (with a conductance guard), and merge tiny communities.
"""

from __future__ import annotations

import random
from collections import defaultdict, deque
from typing import Dict, Hashable, Optional

import networkx as nx

__all__ = ["SpiderCommunityDetection", "spider"]

# A graph with an average degree below this value is "sparse" (citation
# networks such as Cora have about 4). Sparse graphs get more lenient
# acceptance rules and more aggressive merging.
SPARSE_AVG_DEGREE = 6.0


class SpiderCommunityDetection:
    """Spider community detection on an undirected graph.

    Parameters
    ----------
    G:
        Undirected NetworkX graph. Edge weights are ignored. Self-loops are
        removed on a copy, so the caller's graph does not change.
    randomness:
        Probability of a random choice when the algorithm selects a seed.
    max_depth:
        Maximum hop distance from the seed during spider growth.
    seed:
        Seed for the random number generator. The same seed and the same graph
        (with the same node and edge order) give the same partition.
    """

    def __init__(self, G: nx.Graph, randomness: float = 0.1, max_depth: int = 3,
                 seed: Optional[int] = None):
        if G.is_directed():
            raise ValueError("Spider needs an undirected graph")
        if nx.number_of_selfloops(G):
            G = G.copy()
            G.remove_edges_from(list(nx.selfloop_edges(G)))

        self.G = G
        self.randomness = randomness
        self.max_depth = max_depth
        self._rng = random.Random(seed)
        self._m = G.number_of_edges()
        self.node_to_community: Dict[Hashable, int] = {}
        self.communities = defaultdict(set)
        self.community_counter = 0

        self._adj = {u: set(G.neighbors(u)) for u in G.nodes()}
        self._deg = dict(G.degree())
        n = G.number_of_nodes()
        self._is_sparse = (2 * self._m / n if n else 0) < SPARSE_AVG_DEGREE

        # Seed score: a mix of normalized degree, triangle count and local
        # clustering. Sparse graphs give more weight to degree to find hubs.
        max_deg = max(self._deg.values(), default=0) or 1
        triangles = nx.triangles(G)
        max_tri = max(triangles.values(), default=0) or 1
        w_deg, w_tri, w_cc = (0.5, 0.25, 0.25) if self._is_sparse else (0.4, 0.3, 0.3)
        self._seed_score = {}
        for u in G.nodes():
            nbrs = self._adj[u]
            k = len(nbrs)
            local_cc = 0.0
            if k >= 2:
                links = sum(len(self._adj[v] & nbrs) for v in nbrs) // 2  # no label order needed
                local_cc = links / (k * (k - 1) / 2)
            self._seed_score[u] = (w_deg * self._deg[u] / max_deg
                                   + w_tri * triangles[u] / max_tri
                                   + w_cc * local_cc)

        self._seed_centers = []
        self._center_dist = {}  # (center, cutoff) -> {node: hop distance <= cutoff}

    # ------------------------------------------------------------------
    # Phase 1: spider growth
    # ------------------------------------------------------------------

    def _get_sorted_unlabeled_nodes(self) -> list:
        unlabeled = [u for u in self.G.nodes() if u not in self.node_to_community]
        unlabeled.sort(key=lambda u: self._seed_score[u], reverse=True)
        return unlabeled

    def _select_spider_center(self, unlabeled_nodes: list):
        """Pick a seed from the best-scored nodes, far from recent seeds."""
        if not unlabeled_nodes:
            return None
        n = len(unlabeled_nodes)
        pool = unlabeled_nodes[:min(min(max(30, int(n ** 0.4)), 500), n)]

        if not self._seed_centers:
            if self._rng.random() > self.randomness:
                return pool[0]
            return self._rng.choice(pool[:min(5, len(pool))])

        cutoff = 3

        def min_dist_to_recent_centers(v):
            """Hop distance from v to the nearest of the 5 most recent seeds, at most cutoff + 1."""
            mind = cutoff + 1
            for c in self._seed_centers[-5:]:
                key = (c, cutoff)
                if key not in self._center_dist:  # one BFS for each seed, not for each candidate
                    self._center_dist[key] = nx.single_source_shortest_path_length(self.G, c, cutoff=cutoff)
                mind = min(mind, self._center_dist[key].get(v, cutoff + 1))
            return mind

        if self._rng.random() <= self.randomness and len(pool) > 1:
            candidates = self._rng.sample(pool, k=min(10, len(pool)))
        else:
            candidates = pool[:50]

        best_v, best_key = None, (-1, -1.0)
        for v in candidates:
            key = (min_dist_to_recent_centers(v), self._seed_score[v])
            if key > best_key:
                best_v, best_key = v, key
        return best_v if best_v is not None else pool[0]

    def _delta_Q(self, community_nodes: set, volume: int, v) -> float:
        """Modularity gain when node v joins a community with the given volume."""
        m2 = 2 * self._m
        if m2 == 0:
            return 0.0
        e_vC = len(self._adj[v] & community_nodes)
        return (e_vC - (self._deg[v] * volume) / m2) / m2

    def _triangle_gain(self, community_nodes: set, v) -> int:
        """Number of triangles (v, x, y) with x and y in the community."""
        if not community_nodes:
            return 0
        Nv = self._adj[v]
        tri = sum(len(self._adj[x] & Nv & community_nodes) for x in Nv & community_nodes)
        return tri // 2  # each triangle is counted from x and from y

    def _build_spider_community(self, spider_center) -> set:
        community = {spider_center}
        volume = self._deg[spider_center]

        # Collect the unlabeled nodes within max_depth hops, by depth.
        visited = {spider_center}
        queue = deque([(spider_center, 0)])
        candidates_by_depth = defaultdict(list)
        while queue:
            current, depth = queue.popleft()
            if depth >= self.max_depth:
                continue
            for nbr in self.G.neighbors(current):
                if nbr in self.node_to_community or nbr in visited:
                    continue
                visited.add(nbr)
                candidates_by_depth[depth + 1].append(nbr)
                queue.append((nbr, depth + 1))

        for depth in sorted(candidates_by_depth):
            # Look first at the candidates with the most links into the community.
            scored = [(v, len(self._adj[v] & community))
                      for v in candidates_by_depth[depth] if v not in self.node_to_community]
            scored.sort(key=lambda x: x[1], reverse=True)

            for v, _ in scored:
                if v in community:
                    continue
                dQ = self._delta_Q(community, volume, v)
                tri = self._triangle_gain(community, v)
                e_vC = len(self._adj[v] & community)
                deg_v = self._deg[v]
                ratio = e_vC / deg_v if deg_v > 0 else 0
                size = len(community)
                sparse = self._is_sparse

                accept = (
                    dQ > 0.0005                                            # 1: strong modularity gain
                    or ratio >= 0.55                                       # 2: strong internal connection
                    or (dQ > 0.0001 and ratio >= 0.4)                      # 3: good gain and connection
                    or (size <= 6 and tri >= 1 and ratio >= 0.3)           # 4: start a small community
                    or (sparse and ratio >= 0.30 and e_vC >= 2)            # 5: sparse graphs
                    or (size <= 15 and ratio >= 0.32 and e_vC >= 2)        # 6: medium communities
                    or (size > 15 and ratio >= 0.25 and e_vC >= 3)         # 7: large communities
                    or (sparse and size > 15 and ratio >= 0.20 and e_vC >= 3)  # 8: large, sparse
                    or (dQ > -0.0002 and ratio >= 0.45 and e_vC >= 3)      # 9: small loss, well connected
                )
                if accept:
                    volume += deg_v
                    community.add(v)

        return community

    # ------------------------------------------------------------------
    # Phase 2: refinement
    # ------------------------------------------------------------------

    def _rebuild_comms(self):
        comms = defaultdict(set)
        for u, c in self.node_to_community.items():
            comms[c].add(u)
        return {c: S for c, S in comms.items() if S}

    def _comm_stats(self, comms):
        vol = {c: sum(self._deg[u] for u in S) for c, S in comms.items()}
        internal = {c: sum(len(self._adj[u] & S) for u in S) // 2 for c, S in comms.items()}
        return vol, internal

    def _between_edges(self):
        """Cut edges between each pair of communities, keyed (a, b) with a < b.

        Each cut edge is counted from its two endpoints, so the count is
        two times the number of edges. The published results use this count.
        """
        ebt = defaultdict(int)
        for u, cu in self.node_to_community.items():
            for v in self._adj[u]:
                cv = self.node_to_community[v]
                if cu != cv:
                    ebt[(cu, cv) if cu < cv else (cv, cu)] += 1
        return ebt

    def _deltaQ_merge(self, c1, c2, vol, internal, e_between) -> float:
        m = float(self._m)
        if m == 0:
            return 0.0
        before = (internal[c1] / m - (vol[c1] / (2 * m)) ** 2) + (internal[c2] / m - (vol[c2] / (2 * m)) ** 2)
        after = (internal[c1] + internal[c2] + e_between) / m - ((vol[c1] + vol[c2]) / (2 * m)) ** 2
        return after - before

    def _conductance(self, nodes) -> float:
        cut = vol = 0
        for u in nodes:
            vol += self._deg[u]
            cut += sum(1 for v in self._adj[u] if v not in nodes)
        return cut / vol if vol > 0 else 1.0

    def _merge_by_matching(self, s_max=8, min_overlap_edges=2, max_cond=0.97) -> bool:
        """Do one round of disjoint merges, best modularity gain first.

        A pair is a candidate only if one side has at most s_max nodes, the
        merge gives a positive modularity gain, and the merged community has a
        conductance of at most max_cond. Returns True if a merge occurred.
        """
        comms = self._rebuild_comms()
        if not comms:
            return False
        vol, internal = self._comm_stats(comms)

        candidates = []
        for (a, b), eb in self._between_edges().items():
            if eb < min_overlap_edges:
                continue
            if len(comms[a]) > s_max and len(comms[b]) > s_max:
                continue
            dQ = self._deltaQ_merge(a, b, vol, internal, eb)
            if dQ <= 0 or self._conductance(comms[a] | comms[b]) > max_cond:
                continue
            candidates.append((dQ, a, b))

        candidates.sort(reverse=True)
        used = set()
        for _, a, b in candidates:
            if a in used or b in used:
                continue
            if len(comms[a]) > len(comms[b]):  # move the smaller community into the larger
                a, b = b, a
            for u in comms[a]:
                self.node_to_community[u] = b
            used.update((a, b))
        return bool(used)

    def _attach_stragglers(self, allow_soft=False, eps=-1e-12):
        """Attach each unlabeled node to the neighbor community with the best modularity gain.

        If allow_soft is True, accept a small negative gain (down to eps), because
        a singleton gives a large loss in pairwise recall.
        """
        unlabeled = [u for u in self.G if u not in self.node_to_community]
        if not unlabeled:
            return
        comm_nodes = defaultdict(set)
        for u, c in self.node_to_community.items():
            comm_nodes[c].add(u)

        def new_singleton(u):
            cid = max(self.communities.keys(), default=-1) + 1
            self.node_to_community[u] = cid
            self.communities[cid].add(u)
            return cid

        m2 = 2 * self._m
        if m2 == 0:
            for u in unlabeled:
                new_singleton(u)
            return

        comm_vol = {c: sum(self._deg[v] for v in S) for c, S in comm_nodes.items()}
        for u in unlabeled:
            k_u = self._deg[u]
            nbr_comms = dict.fromkeys(self.node_to_community[v] for v in self._adj[u] if v in self.node_to_community)
            best_c, best_gain = None, float("-inf")
            for c in nbr_comms:
                gain = (len(self._adj[u] & comm_nodes[c]) - k_u * comm_vol[c] / m2) / m2
                if gain > best_gain:
                    best_gain, best_c = gain, c

            if best_c is not None and (best_gain > 0 or (allow_soft and best_gain >= eps)):
                self.node_to_community[u] = best_c
                self.communities[best_c].add(u)
            else:
                best_c = new_singleton(u)
                comm_vol[best_c] = 0
            comm_nodes[best_c].add(u)
            comm_vol[best_c] += k_u

    def _nearest_merge_tiny(self, s_min=3):
        """Merge each community with fewer than s_min nodes into its best neighbor community."""
        m2 = 2 * self._m
        if m2 == 0:
            return
        comms = defaultdict(set)
        for u, c in self.node_to_community.items():
            comms[c].add(u)

        for c, S in list(comms.items()):
            if not S or len(S) >= s_min:
                continue
            # dict keeps the first-seen order, which sets the tie-break
            targets = [c2 for c2 in dict.fromkeys(self.node_to_community[v] for u in S for v in self._adj[u]) if c2 != c]
            if not targets:
                continue
            vol_S = sum(self._deg[x] for x in S)
            best_c2, best_gain = None, float("-inf")
            for c2 in targets:
                e_S_c2 = sum(len(self._adj[u] & comms[c2]) for u in S)
                vol_c2 = sum(self._deg[x] for x in comms[c2])
                gain = (e_S_c2 - vol_S * vol_c2 / m2) / m2
                if gain > best_gain:
                    best_gain, best_c2 = gain, c2
            for u in list(S):
                self.node_to_community[u] = best_c2
                comms[best_c2].add(u)
            S.clear()

    def _local_move_refine(self, max_passes=2, eps=1e-12):
        """Louvain-style local moves: move each node to the neighbor community with the best gain."""
        if self._m == 0:
            return
        m2 = 2.0 * self._m
        comm_of = self.node_to_community
        nodes_by_comm = defaultdict(set)
        for u, c in comm_of.items():
            nodes_by_comm[c].add(u)
        comm_tot = {c: sum(self._deg[u] for u in S) for c, S in nodes_by_comm.items()}

        for pass_num in range(max_passes):
            if pass_num < 2:  # the first passes look only at boundary nodes
                candidates = [u for u in self.G if any(comm_of[v] != comm_of[u] for v in self._adj[u])]
            else:
                candidates = list(self.G.nodes())
            self._rng.shuffle(candidates)

            improved = False
            for u in candidates:
                cu = comm_of[u]
                k_u = self._deg[u]
                if k_u == 0:
                    continue
                # Remove u from its community, then find the best community for u.
                base_gain = len(self._adj[u] & nodes_by_comm[cu]) / m2 - k_u * comm_tot[cu] / (m2 * m2)
                comm_tot[cu] -= k_u
                nodes_by_comm[cu].remove(u)

                best_gain, best_c = 0.0, cu
                for c2 in {comm_of[v] for v in self._adj[u]}:
                    gain = (len(self._adj[u] & nodes_by_comm[c2]) / m2
                            - k_u * comm_tot[c2] / (m2 * m2) - base_gain)
                    if gain > best_gain + eps:
                        best_gain, best_c = gain, c2

                nodes_by_comm[best_c].add(u)
                comm_tot[best_c] += k_u
                if best_c != cu:
                    comm_of[u] = best_c
                    improved = True
            if not improved:
                break

    # ------------------------------------------------------------------

    def detect_communities(self) -> Dict[Hashable, int]:
        """Run Spider and return a mapping {node: community id}."""
        # Phase 1: grow spiders until all nodes have a community.
        while True:
            unlabeled = self._get_sorted_unlabeled_nodes()
            center = self._select_spider_center(unlabeled)
            if center is None:
                break
            self._seed_centers.append(center)
            for node in self._build_spider_community(center):
                self.node_to_community[node] = self.community_counter
                self.communities[self.community_counter].add(node)
            self.community_counter += 1

        # Phase 2: refinement.
        self._attach_stragglers(allow_soft=True, eps=-0.001)
        self._local_move_refine(max_passes=3)

        # Merge more aggressively when phase 1 gives many small communities.
        n = self.G.number_of_nodes()
        frag = len(set(self.node_to_community.values())) / n if n else 0
        if self._is_sparse:
            if frag > 0.03:
                max_rounds, s_max, min_edges = 15, max(80, int(0.15 * n)), 1
            elif frag > 0.015:
                max_rounds, s_max, min_edges = 12, max(60, int(0.12 * n)), 1
            else:
                max_rounds, s_max, min_edges = 10, max(50, int(0.10 * n)), 1
        else:
            if frag > 0.08:
                max_rounds, s_max, min_edges = 8, max(35, int(0.07 * n)), 1
            elif frag > 0.04:
                max_rounds, s_max, min_edges = 6, max(25, int(0.05 * n)), 2
            else:
                max_rounds, s_max, min_edges = 5, max(20, int(0.04 * n)), 2

        for _ in range(max_rounds):
            if not self._merge_by_matching(s_max=s_max, min_overlap_edges=min_edges):
                break

        sparse = self._is_sparse
        self._nearest_merge_tiny(s_min=10 if sparse else 6)
        self._local_move_refine(max_passes=2 if sparse else 3)
        self._nearest_merge_tiny(s_min=8 if sparse else 5)
        self._local_move_refine(max_passes=1 if sparse else 2)
        return self.node_to_community


def spider(G: nx.Graph, seed: Optional[int] = None, randomness: float = 0.1,
           max_depth: int = 3) -> Dict[Hashable, int]:
    """Run Spider on G and return a mapping {node: community id}."""
    return SpiderCommunityDetection(G, randomness=randomness, max_depth=max_depth,
                                    seed=seed).detect_communities()
