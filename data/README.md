# Datasets

This folder has the eight real-world networks of the paper, as plain TSV files.
Karate Club comes from NetworkX (`nx.karate_club_graph()`), so it has no folder here.

| Folder | Nodes | Edges | Ground-truth groups | Source |
|---|---:|---:|---:|---|
| `high-school` | 327 | 5,818 | 9 classes | SocioPatterns, Mastrandrea, Fournet and Barrat, PLoS ONE 2015 |
| `primary-school` | 242 | 8,317 | 11 (10 classes and the teachers) | SocioPatterns, Stehlé et al., PLoS ONE 2011 |
| `polblogs` | 1,222 | 16,717 | 2 (political side) | Adamic and Glance 2005, from NetSet |
| `citeseer` | 2,110 | 3,668 | 6 topics | Sen et al., AI Magazine 2008, from NetSet |
| `cora` | 2,485 | 5,069 | 7 topics | Sen et al., AI Magazine 2008, from NetSet |
| `wikischools` | 4,403 | 100,382 | 16 subjects | Wikipedia for Schools, from NetSet |
| `dblp` | 3,762 | 17,587 | 193 | Subset of SNAP com-DBLP |
| `amazon` | 8,035 | 183,663 | 195 | Subset of SNAP com-Amazon |

NetSet is at <https://netset.telecom-paris.fr>. SocioPatterns is at <http://www.sociopatterns.org>.
SNAP is at <https://snap.stanford.edu/data>. The NetSet folders keep the original NetSet `README`.

## File format

- `nodes.tsv`: one line for each node, `node<TAB>label`. The labels are the ground truth.
- `edges.tsv`: one line for each edge, `u<TAB>v<TAB>weight`.

For the school networks, the weight is the number of contacts between the two persons.
For the other networks, the weight is the value that the experiment code stored.
Spider and all metrics ignore the weight.

## How we made the files

We exported each graph from the experiment code of the paper:

- The school networks merge all contacts between two persons into one edge.
- The NetSet networks are undirected and keep the largest connected component.
- The nodes have the numbers 0 to n-1.
- The DBLP and Amazon subsets came to us already processed. The script that selected them is not available.

The line order of the two files is important.
Spider visits the nodes and their neighbors in the graph order.
A different order can give a different partition that is equally valid.
The files keep the node order and the neighbor order of the paper experiments.
Thus `spider_cd.datasets.load()` gives the same graph that the paper used.

## Licenses

The MIT license of this repository applies to the code only. Each dataset keeps the terms of its source:

- `high-school`: SocioPatterns, Creative Commons BY-NC-SA 3.0 (attribution, no commercial use, share-alike).
- `primary-school`: SocioPatterns. Read the terms at <http://www.sociopatterns.org/datasets/>.
- `polblogs`, `citeseer`, `cora`, `wikischools`: the terms of NetSet and of the original authors.
- `dblp`, `amazon`: the terms of the SNAP collection.

We include the files only for research and to reproduce the paper. If you use a dataset, cite its source.
