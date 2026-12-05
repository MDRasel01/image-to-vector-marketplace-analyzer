"""Marketplace supply/competition connector (spec table 10: 'listing count').

Disabled by default. A permitted implementation would use an official API or a
licensed data provider to estimate supply/competition for a keyword. We never
scrape, bypass anti-bot systems, or claim exact sales/download volumes
(spec §7.3). Until configured, returns a truthful unavailable state.

Limitation: listing counts approximate supply, not demand, and may be
personalized/incomplete/not comparable across platforms.
"""
from __future__ import annotations

import os

from .base import DataResult, MarketConnector


class MarketplaceSupplyConnector(MarketConnector):
    name = "marketplace_supply"

    def available(self) -> bool:
        return bool(os.getenv("VMIP_MARKET_SUPPLY_API_KEY"))

    def fetch(self, topic, keywords, geography, time_window) -> DataResult:
        if not self.available():
            return DataResult(
                connector=self.name,
                available=False,
                reason_unavailable="No licensed marketplace-data provider configured.",
                setup_instructions=(
                    "Provide VMIP_MARKET_SUPPLY_API_KEY and implement a terms-compliant "
                    "adapter using an official API or licensed provider. Store source, "
                    "query, geography, time window and collection method for every signal. "
                    "Do not scrape or bypass CAPTCHAs/rate limits/robots rules."
                ),
            )
        raise NotImplementedError(
            "Supply provider key present but no adapter implementation wired."
        )
