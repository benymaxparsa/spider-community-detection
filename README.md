# Spider community detection

[![Paper](https://img.shields.io/badge/paper-Computers%2015(2)%3A83-0a7bbd)](https://doi.org/10.3390/computers15020083)
[![DOI](https://img.shields.io/badge/DOI-10.3390%2Fcomputers15020083-blue)](https://doi.org/10.3390/computers15020083)
[![Zenodo](https://zenodo.org/badge/DOI/10.5281/zenodo.24724732.svg)](https://doi.org/10.5281/zenodo.24724732)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Spider finds communities in an undirected graph.
It grows each community from a strong seed node with a bounded breadth-first search, then refines the partition with modularity and conductance.
The result is a set of communities that are compact and have sharp boundaries.

This repository has the reference implementation of the paper:

> H. A. Harutyunyan and P. Kamalipour. **Spider Community Detection: Seeded Geodesic Expansion with Modularity-Guided Refinement and Greedy Merge Matching.** *Computers* 15(2):83, 2026. <https://doi.org/10.3390/computers15020083>

With one command, you can make the comparison table of the paper again, value for value.

<p align="center">
  <img src="docs/figures/karate.png" width="560" alt="Spider partition of the karate club: two communities, and only nodes 8 and 9 are in a different group from the real split">
</p>

## How Spider works

```mermaid
flowchart LR
    A[Score each node:<br/>degree, triangles,<br/>clustering] --> B[Select seeds:<br/>farthest-first]
    B --> C[Grow a spider<br/>from each seed:<br/>BFS to depth 3]
    C --> D[Attach the<br/>remaining nodes]
    D --> E[Local moves<br/>Louvain style]
    E --> F[Merge matching<br/>with a conductance<br/>guard]
    F --> G[Merge tiny<br/>communities]
```

1. **Seed score.** Each node gets a score from its degree, its triangle count and its clustering coefficient. The weights change with the density of the graph.
2. **Seed selection.** Spider selects seeds with a high score that are far from the seeds it already has (farthest-first, with a small random part).
3. **Spider growth.** From each seed, a bounded breadth-first search adds a candidate node only if the node increases modularity or closes triangles with the spider.
4. **Attachment.** Spider puts each node that no spider took into the neighbor community with the best modularity gain.
5. **Refinement.** Louvain-style local moves improve modularity.
6. **Merge matching.** Spider merges pairs of communities if the merge increases modularity and does not make conductance worse than a limit.
7. **Clean-up.** Spider merges very small communities into their best neighbor.

The result is deterministic for a given seed and a given node order.

## Install

```bash
git clone https://github.com/benymaxparsa/spider-community-detection.git
cd spider-community-detection
pip install -e .                  # Spider and the metrics (networkx, numpy, scipy)
pip install -e ".[experiments]"   # also the baselines: Louvain, Leiden, Infomap
```

## Use

```python
import networkx as nx
from spider_cd import spider, evaluate

G = nx.karate_club_graph()
communities = spider(G, seed=42)          # {node: community id}

truth = {u: int(G.nodes[u]["club"] == "Mr. Hi") for u in G}
print(evaluate(G, communities, truth))    # NMI, ARI, F1, modularity, conductance, ...
```

Spider accepts any undirected NetworkX graph with hashable node labels. It does not change the input graph.
Install with `-e` (editable): the dataset loader finds `data/` from the source folder. For other locations, set `SPIDER_DATA` to the data folder.
For a full example, run `python examples/quickstart.py --plot`.

## Reproduce the paper

```bash
pip install -e ".[experiments]"
python experiments/reproduce_paper.py               # 9 datasets, Spider and 5 baselines
python experiments/reproduce_paper.py --spider-only # Spider only, no optional packages
python experiments/reproduce_paper.py karate cora   # some datasets only
```

The script writes `results/real_datasets.csv` and `results/real_datasets.md`.
It compares each value with [`experiments/paper_results.csv`](experiments/paper_results.csv) and stops with an error if a Spider result is different.
All the datasets are in [`data/`](data/), so you do not have to download them.
On a laptop, a full run takes approximately 2 minutes, plus the time to load the data.

In our tests, Spider gave the same results with the newest library versions (NetworkX 3.7, Python 3.15).
Leiden and Infomap results change with the versions of `leidenalg` and `infomap`.
To get all 54 values of the paper table, install the versions of the paper:

```bash
pip install -r requirements-paper.txt && pip install -e . --no-deps
```

### Results

Values from the paper (seed 42). Bold shows where Spider has the best F1 of all six methods.

| Dataset | Nodes | Spider NMI | Spider ARI | Spider F1 | Best baseline F1 |
|---|---:|---:|---:|---:|---|
| Karate Club | 34 | 0.677 | 0.772 | **0.882** | 0.764 (Infomap) |
| High School | 327 | 0.969 | 0.914 | 0.924 | 1.000 (Infomap) |
| Primary School | 242 | 0.883 | 0.761 | **0.787** | 0.626 (Leiden) |
| Political Blogs | 1,222 | 0.729 | 0.819 | **0.910** | 0.894 (LabelProp) |
| CiteSeer | 2,110 | 0.340 | 0.197 | 0.273 | 0.402 (Infomap) |
| Cora | 2,485 | 0.479 | 0.331 | **0.424** | 0.394 (Infomap) |
| Wiki Schools | 4,403 | 0.309 | 0.219 | **0.325** | 0.314 (Leiden) |
| DBLP | 3,762 | 0.961 | 0.731 | 0.733 | 0.836 (LabelProp) |
| Amazon | 8,035 | 0.824 | 0.276 | 0.283 | 0.294 (LabelProp) |

The baselines are Louvain, Leiden, Infomap, Clauset-Newman-Moore (CNM) and label propagation.
The script output has the full table with modularity and conductance.

<p align="center">
  <img src="docs/figures/f1_comparison.png" width="720" alt="Bar chart of pairwise F1 for Spider and the five baselines on the nine datasets">
  <br><sub>Figure from the paper (CC BY 4.0).</sub>
</p>

## Metrics

[`spider_cd.metrics`](src/spider_cd/metrics.py) has all the metrics of the paper:

| Function | Metric |
|---|---|
| `nmi` | Normalized mutual information (arithmetic mean) |
| `ari` | Adjusted Rand index |
| `pairwise_scores` | Pairwise precision, recall and F1 |
| `modularity` | Newman modularity |
| `conductance` | Average conductance of the communities (lower is better) |
| `gdm`, `wgdm` | Geodesic Distance Modularity of one community, and its size-weighted average |

The tests compare NMI and ARI with scikit-learn and modularity with NetworkX.
GDM comes from earlier work of Bakhtar and Harutyunyan. The weighted average wGDM comes from Kamalipour and Harutyunyan, IEEE SNAMS 2025.

## Repository layout

```
src/spider_cd/      algorithm.py (Spider), metrics.py, datasets.py, baselines.py
experiments/        reproduce_paper.py and the reference values of the paper
data/               the eight real-world networks as TSV files (see data/README.md)
examples/           quickstart.py
tests/              unit tests and a check against the paper values
```

## Tests

```bash
pip install -e ".[test]"
pytest
```

The tests do a check of determinism, input safety, edge cases (empty graph, isolated nodes, string labels), the metrics, and the paper values for five datasets.

## Cite

If you use Spider, please cite the paper. To cite the code itself, use the Zenodo DOI [10.5281/zenodo.24724732](https://doi.org/10.5281/zenodo.24724732). GitHub also shows a "Cite this repository" button from [`CITATION.cff`](CITATION.cff).

```bibtex
@article{harutyunyan2026spider,
  author  = {Harutyunyan, Hovhannes A. and Kamalipour, Parsa},
  title   = {Spider Community Detection: Seeded Geodesic Expansion with
             Modularity-Guided Refinement and Greedy Merge Matching},
  journal = {Computers},
  volume  = {15},
  number  = {2},
  pages   = {83},
  year    = {2026},
  doi     = {10.3390/computers15020083}
}
```

## Authors

The authors of the paper are in alphabetical order.
Parsa Kamalipour designed and implemented Spider and did the experiments.
Hovhannes A. Harutyunyan supervised the work at Concordia University, Montréal.

## License

The code is under the MIT license. See [LICENSE](LICENSE).
The MIT license does not apply to the datasets in `data/`. Each dataset keeps the license of its source. See [data/README.md](data/README.md).
