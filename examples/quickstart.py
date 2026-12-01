"""Run Spider on Zachary's karate club and compare with the real split of the club.

    python examples/quickstart.py            # print the result
    python examples/quickstart.py --plot     # also save docs/figures/karate.png (needs matplotlib)
"""

import sys
from pathlib import Path

import networkx as nx

from spider_cd import evaluate, spider

G = nx.karate_club_graph()
truth = {u: int(G.nodes[u]["club"] == "Mr. Hi") for u in G}

communities = spider(G, seed=42)
scores = evaluate(G, communities, truth, with_wgdm=True)

print(f"Spider found {scores['communities']} communities in {G.number_of_nodes()} nodes")
for name in ("nmi", "ari", "f1", "modularity", "conductance", "wgdm"):
    print(f"  {name:<12}{scores[name]:.3f}")

if "--plot" in sys.argv:
    import matplotlib.pyplot as plt

    pos = nx.spring_layout(G, seed=3)
    wrong = [u for u in G if (communities[u] == communities[0]) != (truth[u] == truth[0])]
    fig, ax = plt.subplots(figsize=(7, 5.2))
    nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.25)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=320, edgecolors="white",
                           node_color=["#2a6fdb" if communities[u] == communities[0] else "#e8833a" for u in G])
    nx.draw_networkx_nodes(G, pos, nodelist=wrong, ax=ax, node_size=320, node_color="none",
                           edgecolors="black", linewidths=2)
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=8, font_color="white")
    ax.set_title(f"Spider on the karate club: {scores['communities']} communities, "
                 f"NMI {scores['nmi']:.2f}, F1 {scores['f1']:.2f}\n"
                 f"black ring = node not in the same group as in the real split ({len(wrong)} of {len(G)})",
                 fontsize=10)
    ax.axis("off")
    out = Path(__file__).resolve().parents[1] / "docs" / "figures" / "karate.png"
    fig.savefig(out, dpi=160, bbox_inches="tight")
    print(f"Saved {out}")
