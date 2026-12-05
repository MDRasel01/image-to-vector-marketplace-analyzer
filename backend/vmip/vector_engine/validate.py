"""SVG technical validation & sanitization (spec section 4 and section 14).

Produces a machine-checkable validation report and computes vector diagnostics.
The single most important check: an SVG that only embeds a raster image is NOT a
successful vectorization (spec 3.3 / 4.1 / release gate 16.3).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from lxml import etree

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
VECTOR_PRIMITIVES = {"path", "polygon", "rect", "circle", "ellipse", "line", "polyline"}
# Path command letters (upper/lower) for node counting.
_PATH_CMD_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})|rgba?\([^)]*\)")


@dataclass
class ValidationReport:
    status: str = "pending"            # pass | warn | fail
    is_genuine_vector: bool = False
    checks: list[dict] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    def add(self, check_id: str, level: str, ok: bool, message: str, evidence=None):
        self.checks.append({
            "id": check_id, "level": level, "ok": ok,
            "message": message, "evidence": evidence or {},
        })

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "is_genuine_vector": self.is_genuine_vector,
            "checks": self.checks,
            "metrics": self.metrics,
        }


def _localname(tag) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.split("}")[-1]


def _parse(svg_text: str):
    # XXE/entity hardening (spec §14): no DTD/external entity resolution.
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False,
        dtd_validation=False, huge_tree=False,
    )
    return etree.fromstring(svg_text.encode("utf-8"), parser=parser)


def sanitize_svg(svg_text: str) -> str:
    """Strip scripts, event handlers and unsafe external references (spec §14)."""
    try:
        root = _parse(svg_text)
    except etree.XMLSyntaxError:
        return svg_text  # validation will fail it; nothing safe to strip

    for el in list(root.iter()):
        if not isinstance(el.tag, str):
            continue
        ln = _localname(el.tag)
        if ln in {"script", "foreignObject"}:
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
            continue
        for attr in list(el.attrib):
            aln = attr.split("}")[-1].lower()
            val = el.attrib[attr]
            if aln.startswith("on"):
                del el.attrib[attr]
            elif aln in {"href"} or attr == f"{{{XLINK_NS}}}href":
                v = val.strip().lower()
                # Allow only internal fragment refs (#id). Block http(s)/file/data-URL scripts.
                if not v.startswith("#"):
                    del el.attrib[attr]
    return etree.tostring(root, encoding="unicode")


def _count_nodes(d: str) -> int:
    return len(_PATH_CMD_RE.findall(d or ""))


def _estimate_shape_area(el, ln: str) -> float:
    try:
        if ln == "rect":
            return float(el.get("width", 0)) * float(el.get("height", 0))
        if ln == "circle":
            r = float(el.get("r", 0))
            return math.pi * r * r
        if ln == "ellipse":
            return math.pi * float(el.get("rx", 0)) * float(el.get("ry", 0))
        if ln == "path":
            nums = [float(x) for x in _NUM_RE.findall(el.get("d", ""))]
            xs, ys = nums[0::2], nums[1::2]
            if xs and ys:
                return (max(xs) - min(xs)) * (max(ys) - min(ys))
    except Exception:
        return 0.0
    return 0.0


def validate_svg(svg_text: str) -> ValidationReport:
    rep = ValidationReport()

    # 1. Parses successfully (spec 4.1).
    try:
        root = _parse(svg_text)
    except etree.XMLSyntaxError as e:
        rep.add("SVG-PARSE", "blocker", False, f"SVG does not parse: {e}")
        rep.status = "fail"
        return rep
    rep.add("SVG-PARSE", "blocker", True, "SVG parses as well-formed XML.")

    if _localname(root.tag) != "svg":
        rep.add("SVG-ROOT", "blocker", False, "Root element is not <svg>.")
        rep.status = "fail"
        return rep

    elements = list(root.iter())
    counts: dict[str, int] = {}
    for el in elements:
        if isinstance(el.tag, str):
            counts[_localname(el.tag)] = counts.get(_localname(el.tag), 0) + 1

    # 2. Embedded-raster-only detection (the critical gate, spec 3.3/4.1).
    image_count = counts.get("image", 0)
    vector_count = sum(counts.get(p, 0) for p in VECTOR_PRIMITIVES)
    genuine = vector_count > 0
    rep.is_genuine_vector = genuine
    if image_count > 0 and vector_count == 0:
        rep.add("VEC-GENUINE", "blocker", False,
                "SVG contains only embedded raster image(s) and no vector "
                "geometry. This is not a successful vectorization.",
                {"image_elements": image_count})
    elif not genuine:
        rep.add("VEC-GENUINE", "blocker", False,
                "SVG contains no genuine vector primitives (path/polygon/etc.).")
    else:
        rep.add("VEC-GENUINE", "blocker", True,
                f"Contains {vector_count} genuine vector primitive(s).",
                {"vector_primitives": vector_count, "image_elements": image_count})

    # 3. Scripts / event handlers / unsafe refs (spec §14 / 4.1).
    script_count = counts.get("script", 0)
    unsafe_refs = 0
    inline_events = 0
    for el in elements:
        if not isinstance(el.tag, str):
            continue
        for attr, val in el.attrib.items():
            aln = attr.split("}")[-1].lower()
            if aln.startswith("on"):
                inline_events += 1
            if (aln == "href" or attr == f"{{{XLINK_NS}}}href") and not val.strip().startswith("#"):
                unsafe_refs += 1
    unsafe = script_count + inline_events + unsafe_refs
    rep.add("SEC-SCRIPT", "blocker", unsafe == 0,
            "No scripts/event handlers/external references found."
            if unsafe == 0 else
            f"Found unsafe content: {script_count} script, {inline_events} "
            f"event handler(s), {unsafe_refs} external ref(s). Will be sanitized.",
            {"script": script_count, "events": inline_events, "external_refs": unsafe_refs})

    # 4. viewBox / dimensions (spec 4.1).
    has_viewbox = root.get("viewBox") is not None
    has_dims = root.get("width") is not None and root.get("height") is not None
    rep.add("SVG-VIEWBOX", "warning", has_viewbox or has_dims,
            "viewBox or width/height present." if (has_viewbox or has_dims)
            else "Missing viewBox and width/height; scaling may be ambiguous.")

    # 5. Node complexity (spec 4.1: excessive nodes / pathological complexity).
    total_nodes = 0
    open_paths = 0
    path_els = [e for e in elements if _localname(e.tag) == "path"]
    for p in path_els:
        d = p.get("d", "")
        total_nodes += _count_nodes(d)
        if "z" not in d.lower() and p.get("fill", "").lower() not in {"none", ""}:
            open_paths += 1
    MAX_REASONABLE_NODES = 120_000
    rep.add("VEC-COMPLEXITY", "warning", total_nodes <= MAX_REASONABLE_NODES,
            f"Total path nodes: {total_nodes}."
            + ("" if total_nodes <= MAX_REASONABLE_NODES
               else " Very high — file may be slow/large (photographic input?)."),
            {"total_nodes": total_nodes})

    # 6. Open paths where closed expected (spec 4.1).
    rep.add("VEC-OPENPATH", "informational", open_paths == 0,
            "No filled open paths detected." if open_paths == 0
            else f"{open_paths} filled path(s) are not explicitly closed.",
            {"open_filled_paths": open_paths})

    # 7. Tiny stray shapes / speckles (spec 4.1).
    areas = []
    for el in elements:
        ln = _localname(el.tag)
        if ln in VECTOR_PRIMITIVES:
            areas.append(_estimate_shape_area(el, ln))
    tiny = sum(1 for a in areas if 0 < a < 2.0)
    rep.add("VEC-SPECKLE", "informational", tiny == 0,
            "No tiny stray shapes detected." if tiny == 0
            else f"{tiny} very small shape(s) detected (possible speckles).",
            {"tiny_shapes": tiny})

    # Metrics (spec 3.5 diagnostics).
    colors = set(_COLOR_RE.findall(svg_text))
    for el in elements:
        for key in ("fill", "stroke"):
            v = (el.get(key) or "").strip()
            if v and v.lower() != "none":
                colors.add(v)
    width = root.get("width")
    height = root.get("height")
    vb = root.get("viewBox")
    if (not width or not height) and vb:
        parts = vb.split()
        if len(parts) == 4:
            width, height = parts[2], parts[3]
    rep.metrics = {
        "width": width, "height": height,
        "path_count": counts.get("path", 0),
        "shape_count": vector_count,
        "node_count": total_nodes,
        "color_count": len(colors),
        "embedded_raster": image_count > 0,
        "estimated_svg_bytes": len(svg_text.encode("utf-8")),
        "element_counts": counts,
    }

    # Overall status.
    blockers_failed = any(c["level"] == "blocker" and not c["ok"] for c in rep.checks)
    warnings_failed = any(c["level"] == "warning" and not c["ok"] for c in rep.checks)
    rep.status = "fail" if blockers_failed else ("warn" if warnings_failed else "pass")
    return rep
