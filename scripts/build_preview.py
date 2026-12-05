#!/usr/bin/env python3
"""Build a self-contained PREVIEW.html from a REAL pipeline run.

This runs the actual VMIP pipeline (classify → vectorize → validate → analyse)
on a generated sample image and embeds the genuine outputs — the real SVG, real
metrics, real validation checks, real readiness scores and real source-linked
findings. The data is clearly labelled as a DEMONSTRATION run on a sample image;
nothing is fabricated. Open PREVIEW.html directly in a browser — no backend
required.

Usage: python scripts/build_preview.py [output_path]
"""
import base64
import html
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image, ImageDraw  # noqa: E402


def sample_image() -> bytes:
    img = Image.new("RGBA", (512, 512), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([40, 40, 472, 472], fill=(37, 99, 235, 255))       # blue disc
    d.ellipse([120, 120, 392, 392], fill=(250, 204, 21, 255))    # yellow ring
    d.ellipse([180, 180, 332, 332], fill=(255, 255, 255, 255))   # hole
    d.polygon([(256, 70), (300, 200), (212, 200)], fill=(239, 68, 68, 255))  # red tri
    for i in range(8):
        d.line([(60 + i*55, 60), (60 + i*55, 452)], fill=(17, 24, 39, 60), width=2)
    buf = io.BytesIO(); img.save(buf, format="PNG"); return buf.getvalue()


def run_pipeline():
    from vmip.services.image_classifier import classify_image
    from vmip.services.preprocessing import preprocess, PreprocessParams
    from vmip.vector_engine import (get_engine, VectorizeParams, validate_svg,
                                    sanitize_svg, render_sanity_check)
    from vmip.platform_intelligence import (rules_for, platforms, evaluate_platform,
                                            compute_readiness, ComplianceContext)
    from vmip.market_intelligence import assess_opportunity

    png = sample_image()
    cls = classify_image(png)
    proc, _ = preprocess(png, PreprocessParams(background="preserve"))
    eng = get_engine("vtracer")
    res = eng.vectorize(proc, VectorizeParams.from_preset(cls.recommended_preset))
    svg = sanitize_svg(res.svg)
    vrep = validate_svg(svg)
    render = render_sanity_check(svg)

    asset = {"width": 512, "height": 512, "rights_declaration": "original",
             "image_class": cls.image_class}
    meta = {"title": "blue sun emblem", "keywords": ["sun", "emblem", "blue", "badge"]}
    platform_blocks = []
    for p in platforms():
        bundle = rules_for(p["slug"])
        rec_fmt = "png" if not p["accepts_vector_upload"] else "svg"
        ctx = ComplianceContext(metrics=vrep.metrics, asset=asset,
                                target_format=rec_fmt, metadata=meta,
                                export_px={"width": 6000, "height": 6000})
        findings = evaluate_platform(bundle, ctx)
        readiness = compute_readiness(findings, outcome_count=0)
        mtype = p["marketplace_type"]
        opp = assess_opportunity(
            "sales_potential" if mtype == "pod" else "download_potential",
            mtype, meta["title"], meta["keywords"])
        order = {"fail": 0, "warning": 1, "unknown": 2, "pass": 3}
        findings.sort(key=lambda f: order.get(f.status, 4))
        platform_blocks.append({"platform": p, "readiness": readiness.__dict__,
                                "opportunity": opp.__dict__,
                                "findings": [f.as_dict() for f in findings],
                                "sources": bundle["sources"]})
    return {
        "image_png_b64": base64.b64encode(png).decode(),
        "classification": {"image_class": cls.image_class, "confidence": cls.confidence,
                           "warning": cls.warning, "preset": cls.recommended_preset,
                           "features": cls.features},
        "svg": svg, "metrics": vrep.metrics,
        "validation": vrep.as_dict(), "render": render,
        "platforms": platform_blocks,
        "engine_version": eng.version,
    }


def badge(s):
    cls = {"pass": "ok", "ready": "ok", "fail": "bad", "blocked": "bad",
           "warning": "warn", "needs_minor_fixes": "warn", "needs_fixes": "warn"}.get(s, "unk")
    return f'<span class="b {cls}">{html.escape(str(s))}</span>'


def build_html(data: dict) -> str:
    m = data["metrics"]
    checks = "".join(
        f'<div class="chk">{badge("pass" if c["ok"] else ("fail" if c["level"]=="blocker" else "warn"))}'
        f'<div><b>{html.escape(c["id"])}</b> <span class="muted">{html.escape(c["level"])}</span><br>'
        f'<span class="muted">{html.escape(c["message"])}</span></div></div>'
        for c in data["validation"]["checks"])

    rows = ""
    details = ""
    for i, p in enumerate(data["platforms"]):
        r = p["readiness"]; o = p["opportunity"]; meta = p["platform"]
        opp = "Insufficient data" if o["score"] is None else f'{o["score"]}/100 ({o["confidence"]})'
        rows += (f'<tr onclick="showP({i})"><td><b>{html.escape(meta["name"])}</b><br>'
                 f'<span class="muted small">{html.escape(meta["marketplace_type"])}</span></td>'
                 f'<td>{"n/a" if r["score"] is None else str(r["score"])+"/100"} {badge(r["label"])}</td>'
                 f'<td>{badge("blocked") if r["has_blocker"] else "—"}</td>'
                 f'<td>{html.escape(o["score_type"].replace("_"," "))}<br>{html.escape(opp)}</td>'
                 f'<td class="muted small">{"available" if r["probability_available"] else "disabled"}</td></tr>')
        fh = "".join(
            f'<div class="finding">{badge(f["status"])} <b>{html.escape(f["rule_title"])}</b> '
            f'<span class="muted small">({html.escape(f["category"])}/{html.escape(f["severity"])}, '
            f'verify:{html.escape(f["verification_status"])})'
            + (f' · <a href="{html.escape(f["source_url"])}" target="_blank" rel="noopener">source</a>' if f.get("source_url") else "")
            + f'</span><br><span class="muted small">{html.escape(f["explanation"])}</span></div>'
            for f in p["findings"])
        src = "".join(f'<div class="small"><a href="{html.escape(s["url"])}" target="_blank" rel="noopener">{html.escape(s["title"])}</a> — {html.escape(s["status"])}, checked {html.escape(str(s.get("checked_at","n/a")))}</div>' for s in p["sources"])
        details += (f'<div class="pdetail" id="p{i}" style="display:none">'
                    f'<h3>{html.escape(meta["name"])} — findings</h3>'
                    f'<p class="muted small">{html.escape(r["probability_note"])}</p>{fh}'
                    f'<h4>Sources</h4>{src}</div>')

    cls = data["classification"]
    warn = f'<div class="warnbox">⚠ {html.escape(cls["warning"])}</div>' if cls.get("warning") else ""
    svg_data_uri = "data:image/svg+xml;base64," + base64.b64encode(data["svg"].encode()).decode()

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VMIP — Preview</title>
<style>
:root{{--bg:#0f1115;--panel:#171a21;--panel2:#1e222b;--line:#2a2f3a;--text:#e6e9ef;--muted:#9aa4b2;--accent:#4c8dff;--ok:#2ecc71;--warn:#f5b301;--bad:#ff5c5c;--unk:#8a93a3}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,Segoe UI,Roboto,sans-serif;line-height:1.5}}
.wrap{{max-width:1040px;margin:0 auto;padding:22px 18px 60px}}
.demo{{background:#3a2f00;color:var(--warn);border:1px solid var(--warn);border-radius:10px;padding:12px 16px;margin-bottom:18px;font-weight:600}}
h1{{font-size:24px;margin:6px 0}} h2{{font-size:18px;margin-top:28px;border-bottom:1px solid var(--line);padding-bottom:6px}} h3{{margin:4px 0}}
.muted{{color:var(--muted)}} .small{{font-size:12.5px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin:14px 0}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}} @media(max-width:760px){{.grid{{grid-template-columns:1fr}}}}
.checker{{background-image:conic-gradient(#2a2f3a 25%,transparent 0 50%,#2a2f3a 0 75%,transparent 0);background-size:20px 20px;background-color:#20242e;border-radius:10px;padding:10px;text-align:center}}
.checker img{{max-width:100%;max-height:300px}}
.metrics{{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}} .metrics span{{background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:4px 9px;font-size:12.5px}}
.chk,.finding{{border-bottom:1px solid var(--line);padding:7px 0;display:flex;gap:8px;align-items:baseline}}
.finding{{display:block}}
.b{{font-size:11px;padding:2px 8px;border-radius:10px;font-weight:700;color:#07120a}}
.b.ok{{background:var(--ok)}} .b.bad{{background:var(--bad);color:#fff}} .b.warn{{background:var(--warn)}} .b.unk{{background:var(--unk);color:#fff}}
table{{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:10px}} th,td{{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line)}} th{{color:var(--muted)}}
tbody tr{{cursor:pointer}} tbody tr:hover{{background:var(--panel2)}}
.warnbox{{background:#3a2f00;color:var(--warn);border:1px solid var(--warn);border-radius:8px;padding:8px 12px;margin:8px 0;font-size:13px}}
a{{color:var(--accent)}} .legend span{{margin-right:12px}}
</style></head><body><div class="wrap">
<div class="demo">DEMONSTRATION — these are REAL outputs from the VMIP pipeline run on a generated sample image
(engine {html.escape(data['engine_version'])}). They are a live demo on sample artwork, not real marketplace
performance. No approval rates, sales or download counts are fabricated anywhere.</div>

<h1>▚ Vector Market Intelligence Platform — Preview</h1>
<p class="muted">Raster → genuine editable vector, then platform readiness + market opportunity with source-linked evidence.</p>

<h2>1 · Upload &amp; classification</h2>
<div class="panel">
  <p>Detected image class: <b>{html.escape(cls['image_class'])}</b> ({html.escape(cls['confidence'])} confidence) · recommended preset: <b>{html.escape(cls['preset'])}</b></p>
  {warn}
  <p class="muted small">Features: {html.escape(json.dumps(cls['features']))}</p>
</div>

<h2>2 · Vectorization result (real geometry)</h2>
<div class="grid">
  <div class="panel"><h3>Original (raster)</h3><div class="checker"><img src="data:image/png;base64,{data['image_png_b64']}"></div></div>
  <div class="panel"><h3>Vector (SVG paths)</h3><div class="checker"><img src="{svg_data_uri}"></div></div>
</div>
<div class="panel">
  <div class="metrics">
    <span>paths: <b>{m.get('path_count')}</b></span><span>shapes: <b>{m.get('shape_count')}</b></span>
    <span>nodes: <b>{m.get('node_count')}</b></span><span>colors: <b>{m.get('color_count')}</b></span>
    <span>size: <b>{round(m.get('estimated_svg_bytes',0)/1024,1)} KB</b></span>
    <span>embedded raster: <b>{m.get('embedded_raster')}</b></span>
    <span>render check: <b>{data['render'].get('ok')}</b></span>
  </div>
  <p class="small">Overall validation: {badge(data['validation']['status'])} · genuine vector: {badge('pass' if data['validation']['is_genuine_vector'] else 'fail')}</p>
</div>

<h2>3 · Quality &amp; technical validation</h2>
<div class="panel">{checks}</div>

<h2>4 · Platform analysis</h2>
<p class="legend small"><span>{badge('ready')} ready</span><span>{badge('warn')} needs fixes</span><span>{badge('blocked')} blocker</span><span>{badge('unknown')} unknown</span> — click a row for findings.</p>
<div class="panel">
  <table><thead><tr><th>Platform</th><th>Readiness (index)</th><th>Blocker</th><th>Market opportunity</th><th>Approval prob.</th></tr></thead>
  <tbody>{rows}</tbody></table>
  {details}
</div>

<h2>5 · How to read these scores (honesty)</h2>
<div class="panel"><ul class="small">
  <li><b>Readiness</b> is an index of compliance with known, verified rules — not a probability of acceptance.</li>
  <li><b>Market opportunity</b> shows <i>Insufficient data</i> here because no permitted market-data connector is configured — no numbers are invented.</li>
  <li><b>Approval probability</b> is <b>disabled</b> until a calibrated, representative outcome dataset exists.</li>
  <li>Every finding links to the <b>official source rule</b> with its verification date.</li>
  <li>IP detection is a risk signal, not legal advice. Native .ai export is out of scope and never faked.</li>
</ul></div>

<p class="muted small">Full runnable product, API and tests are in COMPLETE_PROJECT.zip. Run locally with:
<code>uvicorn vmip.main:app --app-dir backend</code> then open http://localhost:8000</p>
</div>
<script>
function showP(i){{document.querySelectorAll('.pdetail').forEach(function(e){{e.style.display='none'}});var el=document.getElementById('p'+i);if(el)el.style.display='block';}}
showP(0);
</script>
</body></html>"""


def main():
    data = run_pipeline()
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "PREVIEW.html"
    out.write_text(build_html(data), encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
