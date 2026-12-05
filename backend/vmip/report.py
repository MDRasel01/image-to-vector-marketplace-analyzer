"""Report rendering (spec §10.5 / table 4 'Analysis report').

Renders the structured analysis report as JSON (canonical) or a self-contained
HTML document for download. Every score shows methodology/confidence/coverage,
and all demo content elsewhere is labelled; this renderer only formats real
analysis data passed to it.
"""
from __future__ import annotations

import html
import json


def report_to_json(report: dict) -> str:
    return json.dumps(report, indent=2, default=str)


def _badge(status: str) -> str:
    colors = {"pass": "#1a7f37", "fail": "#cf222e", "warning": "#9a6700",
              "unknown": "#57606a", "blocked": "#cf222e", "ready": "#1a7f37"}
    c = colors.get(status, "#57606a")
    return f'<span style="background:{c};color:#fff;padding:2px 8px;border-radius:10px;font-size:12px">{html.escape(status)}</span>'


def report_to_html(report: dict, *, demo: bool = False) -> str:
    rows = []
    for p in report.get("platforms", []):
        meta = p["platform"]
        r = p["readiness"]
        opp = p["market_opportunity"]
        score = r.get("score")
        score_txt = f"{score}/100" if score is not None else "n/a"
        opp_score = opp.get("score")
        opp_txt = (f"{opp_score}/100 ({opp.get('confidence')})"
                   if opp_score is not None else "Insufficient data")
        findings_html = ""
        for f in p["findings"]:
            src = f.get("source_url", "")
            link = f' · <a href="{html.escape(src)}" target="_blank" rel="noopener">source</a>' if src else ""
            findings_html += (
                f'<li>{_badge(f["status"])} <b>{html.escape(f["rule_title"])}</b> '
                f'<small>({html.escape(f["category"])}/{html.escape(f["severity"])})</small>'
                f'{link}<br><span style="color:#444">{html.escape(f["explanation"])}</span></li>'
            )
        rows.append(f"""
        <section class="platform">
          <h3>{html.escape(meta['name'])} <small>({html.escape(meta['marketplace_type'])})</small></h3>
          <p>Readiness index: <b>{score_txt}</b> {_badge(r.get('label',''))} ·
             Market {html.escape(opp.get('score_type',''))}: <b>{html.escape(opp_txt)}</b></p>
          <p style="color:#9a6700">{html.escape(r.get('probability_note',''))}</p>
          <ul class="findings">{findings_html}</ul>
        </section>""")

    metrics = report.get("vector_quality", {}).get("metrics", {})
    demo_banner = ('<div class="demo">DEMONSTRATION DATA — sample analysis, not real '
                   'marketplace performance.</div>') if demo else ""
    disclaimers = "".join(f"<li>{html.escape(d)}</li>" for d in report.get("disclaimers", []))

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>VMIP Analysis Report</title>
<style>
 body{{font-family:system-ui,Segoe UI,Roboto,sans-serif;max-width:900px;margin:24px auto;color:#1b1b1f;padding:0 16px}}
 h1{{font-size:22px}} h3{{margin-bottom:4px}}
 .demo{{background:#fff3cd;border:1px solid #ffe69c;padding:10px;border-radius:8px;margin:12px 0;font-weight:600}}
 .platform{{border:1px solid #d0d7de;border-radius:10px;padding:14px;margin:14px 0}}
 .findings{{list-style:none;padding-left:0}} .findings li{{margin:8px 0;border-bottom:1px solid #eee;padding-bottom:8px}}
 .metrics span{{display:inline-block;background:#f2f4f8;border-radius:6px;padding:4px 8px;margin:3px}}
 footer{{color:#57606a;font-size:12px;margin-top:24px}}
</style></head><body>
{demo_banner}
<h1>Vector Market Intelligence — Analysis Report</h1>
<p>Generated: {html.escape(str(report.get('generated_at','')))} ·
   Engine {html.escape(report.get('versions',{}).get('engine_version',''))} ·
   Rules schema {html.escape(report.get('versions',{}).get('rules_schema_version',''))}</p>
<h2>Vector quality</h2>
<p>Status: {_badge(report.get('vector_quality',{}).get('validation_status','pending'))}</p>
<div class="metrics">
 <span>paths: {metrics.get('path_count','?')}</span>
 <span>shapes: {metrics.get('shape_count','?')}</span>
 <span>nodes: {metrics.get('node_count','?')}</span>
 <span>colors: {metrics.get('color_count','?')}</span>
 <span>size: {round((metrics.get('estimated_svg_bytes',0))/1024,1)} KB</span>
 <span>embedded raster: {metrics.get('embedded_raster','?')}</span>
</div>
<h2>Platform-by-platform</h2>
{''.join(rows)}
<h2>Data coverage, confidence & limitations</h2>
<ul>{disclaimers}</ul>
<footer>Report versions — engine: {html.escape(report.get('versions',{}).get('engine_version',''))},
 model: {html.escape(report.get('versions',{}).get('model_version',''))}.
 Findings link to the official source rule used.</footer>
</body></html>"""
