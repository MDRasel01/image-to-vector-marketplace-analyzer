"""Search-interest / trend connector (spec table 10: 'Search interest/trend').

Disabled by default. Enabling requires a permitted trends data source configured
by the operator (e.g. an official/licensed API) within its terms of use and with
methodology documented (spec §7.3). We ship the interface + unavailable state so
the UI shows a truthful 'data unavailable' rather than inventing interest values.

Limitation surfaced to users: search interest is NOT marketplace purchase intent.
"""
from __future__ import annotations

from .base import DataResult, MarketConnector
from ...config import get_settings


class TrendsConnector(MarketConnector):
    name = "search_trends"

    def available(self) -> bool:
        # Only 'available' when an operator explicitly enables a permitted source.
        return get_settings().google_trends_enabled

    def fetch(self, topic, keywords, geography, time_window) -> DataResult:
        if not self.available():
            return DataResult(
                connector=self.name,
                available=False,
                reason_unavailable="No permitted trends data source is configured.",
                setup_instructions=(
                    "Set VMIP_GOOGLE_TRENDS_ENABLED=true AND implement a permitted, "
                    "terms-compliant trends adapter in this file (e.g. an official or "
                    "licensed API). Document the methodology and rate limits. Do not "
                    "scrape or bypass access controls."
                ),
            )
        # When enabled, a real adapter would populate signals here with source,
        # query, geography, time window and collection method.
        raise NotImplementedError(
            "Trends source enabled but no adapter implementation wired. "
            "Implement fetch() against your permitted data source."
        )
