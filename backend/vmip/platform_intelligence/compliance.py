"""Policy compliance analysis (spec §6.1/6.2/table 8/9).

Evaluates each platform rule against an artifact's measured facts and produces
findings with explicit status, explanation and evidence. Status values:
  pass | fail | warning | unknown
`unknown` is first-class: when a requirement cannot be assessed from the artwork
(account standing, hidden layers, AI provenance), we say so rather than guess.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Formats this tool can actually produce (export.py).
PRODUCIBLE_FORMATS = {"svg", "pdf", "eps", "png"}

# Small, illustrative brand/trademark term list for the metadata risk signal.
# This is NOT legal advice and is intentionally conservative (spec §8).
_TRADEMARK_HINTS = {
    "nike", "adidas", "disney", "marvel", "pixar", "pokemon", "nintendo",
    "coca cola", "coca-cola", "pepsi", "ferrari", "porsche", "gucci", "chanel",
    "louis vuitton", "apple", "iphone", "ipad", "nasa", "star wars", "batman",
    "superman", "mickey mouse", "harry potter", "nfl", "nba", "fifa", "olympics",
}


@dataclass
class Finding:
    rule_id: str
    rule_title: str
    category: str
    severity: str
    status: str
    explanation: str
    evidence: dict = field(default_factory=dict)
    source_url: str = ""
    verification_status: str = ""

    def as_dict(self) -> dict:
        return self.__dict__


@dataclass
class ComplianceContext:
    metrics: dict                      # from ValidationReport.metrics
    asset: dict                        # {width, height, rights_declaration}
    target_format: str = "svg"
    export_px: dict | None = None      # {width, height} planned raster size (POD)
    metadata: dict | None = None       # {title, description, keywords: []}
    manual_answers: dict | None = None  # {rule_id: bool}


def _fmt_producible(accepted: list[str]) -> list[str]:
    return [f for f in accepted if f in PRODUCIBLE_FORMATS]


def evaluate_rule(rule: dict, ctx: ComplianceContext) -> Finding:
    logic = rule.get("implementation_logic", {})
    ltype = logic.get("type")
    base = dict(
        rule_id=rule["id"], rule_title=rule["rule_title"],
        category=rule["category"], severity=rule["severity"],
        source_url=rule.get("source_url", ""),
        verification_status=rule.get("verification_status", ""),
    )

    if ltype == "format_support":
        accepted = logic.get("accepted", [])
        producible = _fmt_producible(accepted)
        if producible:
            return Finding(status="pass",
                           explanation=f"Export a {producible[0].upper()} file "
                                       f"(accepted: {', '.join(a.upper() for a in accepted)}).",
                           evidence={"accepted": accepted, "use": producible}, **base)
        return Finding(status="fail",
                       explanation=f"This platform accepts {', '.join(accepted)} which "
                                   "this tool cannot currently produce.",
                       evidence={"accepted": accepted}, **base)

    if ltype == "no_embedded_raster":
        embedded = bool(ctx.metrics.get("embedded_raster"))
        genuine = ctx.metrics.get("shape_count", 0) > 0
        if embedded or not genuine:
            return Finding(status="fail",
                           explanation="Output is not a genuine editable vector "
                                       "(embedded raster or no vector geometry).",
                           evidence={"embedded_raster": embedded,
                                     "shape_count": ctx.metrics.get("shape_count", 0)}, **base)
        return Finding(status="pass",
                       explanation=f"Genuine vector geometry detected "
                                   f"({ctx.metrics.get('shape_count')} shapes, no embedded raster).",
                       evidence={"shape_count": ctx.metrics.get("shape_count")}, **base)

    if ltype == "max_file_bytes":
        max_bytes = logic.get("max_bytes", 0)
        size = int(ctx.metrics.get("estimated_svg_bytes", 0))
        ok = size <= max_bytes
        return Finding(status="pass" if ok else "warning",
                       explanation=f"Vector size ~{size//1024} KB vs limit {max_bytes//1024} KB."
                                   + ("" if ok else " May exceed the limit after export; simplify or reduce colours."),
                       evidence={"size_bytes": size, "max_bytes": max_bytes}, **base)

    if ltype == "artboard_megapixels":
        w = ctx.asset.get("width", 0) or 0
        h = ctx.asset.get("height", 0) or 0
        mp = (w * h) / 1_000_000 if w and h else 0
        min_mp = logic.get("min_mp", 0)
        max_mp = logic.get("max_mp", 10**9)
        ok = min_mp <= mp <= max_mp
        return Finding(status="pass" if ok else "warning",
                       explanation=f"Source artboard ~{mp:.1f} MP vs recommended {min_mp}–{max_mp} MP."
                                   + ("" if ok else " Set your export artboard within this range."),
                       evidence={"megapixels": round(mp, 2), "min": min_mp, "max": max_mp}, **base)

    if ltype in ("min_dimension_px",):
        w = ctx.asset.get("width", 0) or 0
        h = ctx.asset.get("height", 0) or 0
        ok = w >= logic.get("min_w", 0) and h >= logic.get("min_h", 0)
        return Finding(status="pass" if ok else "warning",
                       explanation=f"Source {w}×{h}px vs recommended "
                                   f"{logic.get('min_w')}×{logic.get('min_h')}px.",
                       evidence={"width": w, "height": h}, **base)

    if ltype == "min_export_px":
        rw, rh = logic.get("recommend_w"), logic.get("recommend_h")
        px = ctx.export_px or {}
        if not px:
            return Finding(status="warning",
                           explanation=f"Export a PNG of at least {rw}×{rh}px to enable the full "
                                       "product range (vectors scale cleanly, so size freely).",
                           evidence={"recommend": [rw, rh]}, **base)
        ok = px.get("width", 0) >= (logic.get("min_w", rw)) and px.get("height", 0) >= (logic.get("min_h", rh))
        return Finding(status="pass" if ok else "warning",
                       explanation=f"Planned export {px.get('width')}×{px.get('height')}px "
                                   f"vs recommended {rw}×{rh}px.",
                       evidence={"export_px": px, "recommend": [rw, rh]}, **base)

    if ltype == "rights_declared":
        decl = ctx.asset.get("rights_declaration")
        if decl:
            return Finding(status="pass",
                           explanation=f"Rights declared as '{decl}'. (Declaration only; not legal clearance.)",
                           evidence={"rights_declaration": decl}, **base)
        return Finding(status="unknown",
                       explanation="No rights declaration recorded. Declare original/licensed/"
                                   "public-domain basis before submitting.",
                       evidence={}, **base)

    if ltype == "metadata_trademark_scan":
        md = ctx.metadata or {}
        text = " ".join([md.get("title", ""), md.get("description", ""),
                         " ".join(md.get("keywords", []) or [])]).lower()
        if not text.strip():
            return Finding(status="unknown",
                           explanation="No metadata provided yet; trademark/IP keyword scan not run.",
                           evidence={}, **base)
        hits = sorted({t for t in _TRADEMARK_HINTS if t in text})
        if hits:
            return Finding(status="warning",
                           explanation="Possible trademark/brand/character terms in metadata. "
                                       "Remove unauthorized names. (Risk signal, not legal advice.)",
                           evidence={"matched_terms": hits}, **base)
        return Finding(status="pass",
                       explanation="No obvious trademark/brand terms found in metadata (heuristic scan).",
                       evidence={}, **base)

    if ltype == "manual_review":
        ans = (ctx.manual_answers or {}).get(rule["id"])
        if ans is True:
            return Finding(status="pass",
                           explanation="Confirmed by user: " + logic.get("prompt", ""),
                           evidence={"answer": True}, **base)
        if ans is False:
            return Finding(status="warning",
                           explanation="User indicated this requirement is not met: " + logic.get("prompt", ""),
                           evidence={"answer": False}, **base)
        return Finding(status="unknown",
                       explanation="Requires manual confirmation: " + logic.get("prompt", ""),
                       evidence={}, **base)

    if ltype == "informational":
        return Finding(status="unknown",
                       explanation=rule["rule_text_summary"],
                       evidence={}, **base)

    return Finding(status="unknown",
                   explanation="No automated check implemented for this rule; manual review.",
                   evidence={}, **base)


def evaluate_platform(rule_bundle: dict, ctx: ComplianceContext) -> list[Finding]:
    return [evaluate_rule(r, ctx) for r in rule_bundle.get("rules", [])]
