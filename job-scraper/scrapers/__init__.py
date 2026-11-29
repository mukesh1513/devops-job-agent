"""Strategy registry: maps strategy name -> module."""
from . import workday, greenhouse, amazon, eightfold, html

STRATEGIES = {
    "workday": workday.scrape,
    "greenhouse": greenhouse.scrape,
    "amazon": amazon.scrape,
    "eightfold": eightfold.scrape,
    "html": html.scrape,
}
