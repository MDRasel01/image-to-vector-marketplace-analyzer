"""Platform adapter interface (spec 11.3: isolate marketplace-specific logic).

Most platform differences are expressed declaratively in the rules/*.json files
and handled by compliance.py. This adapter hook exists for platform-specific
behaviour that cannot be expressed as a simple rule — e.g. recommending the
correct export format/size, or post-processing the finding set. Register a
subclass per platform slug when such logic is needed.
"""
from __future__ import annotations

from ..compliance import ComplianceContext, Finding


class PlatformAdapter:
    slug: str = "base"

    def recommended_export(self, ctx: ComplianceContext) -> dict:
        """Return {format, note} for the best export target for this platform."""
        return {"format": ctx.target_format, "note": ""}

    def post_process(self, findings: list[Finding], ctx: ComplianceContext) -> list[Finding]:
        return findings


class RasterPODAdapter(PlatformAdapter):
    """Redbubble / TeePublic: vectors must be rasterized to a large PNG."""

    def recommended_export(self, ctx: ComplianceContext) -> dict:
        return {"format": "png",
                "note": "This is a raster POD marketplace. Export your vector to a "
                        "large transparent PNG (vectors scale cleanly, so size freely)."}


_ADAPTERS = {
    "redbubble": RasterPODAdapter(),
    "teepublic": RasterPODAdapter(),
}


def get_adapter(slug: str) -> PlatformAdapter:
    return _ADAPTERS.get(slug, PlatformAdapter())
