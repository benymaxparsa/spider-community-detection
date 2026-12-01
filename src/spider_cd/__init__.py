"""Spider community detection (Computers 15(2):83, 2026)."""

from .algorithm import SpiderCommunityDetection, spider
from .metrics import ari, conductance, evaluate, gdm, modularity, nmi, pairwise_scores, wgdm

__version__ = "1.0.0"

__all__ = ["SpiderCommunityDetection", "spider", "evaluate", "nmi", "ari",
           "pairwise_scores", "modularity", "conductance", "gdm", "wgdm"]
