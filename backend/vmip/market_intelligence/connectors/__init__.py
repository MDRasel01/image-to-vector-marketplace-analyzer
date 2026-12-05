from .base import DataResult, MarketConnector, SignalPoint
from .trends import TrendsConnector
from .marketplace_supply import MarketplaceSupplyConnector


def all_connectors() -> list[MarketConnector]:
    return [TrendsConnector(), MarketplaceSupplyConnector()]


def connector_status() -> list[dict]:
    out = []
    for c in all_connectors():
        avail = c.available()
        out.append({"name": c.name, "available": avail,
                    "state": "live" if avail else "unavailable"})
    return out


__all__ = ["DataResult", "MarketConnector", "SignalPoint",
           "TrendsConnector", "MarketplaceSupplyConnector",
           "all_connectors", "connector_status"]
