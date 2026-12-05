"""Unit tests for platform intelligence, scoring and prediction gates."""
from vmip.platform_intelligence import (ComplianceContext, compute_readiness,
                                        evaluate_platform, rules_for, platforms)
from vmip.market_intelligence import assess_opportunity
from vmip.prediction import ApprovalProbabilityModel
from vmip.prediction.evaluation import evaluate_calibration


def _ctx(embedded=False, rights="original"):
    return ComplianceContext(
        metrics={"embedded_raster": embedded, "shape_count": 0 if embedded else 5,
                 "estimated_svg_bytes": 5000, "width": 2000, "height": 2000},
        asset={"width": 4000, "height": 4000, "rights_declaration": rights},
        target_format="svg", metadata={"title": "flower", "keywords": ["flower"]})


def test_all_seven_platforms_present():
    slugs = {p["slug"] for p in platforms()}
    assert {"adobe_stock", "shutterstock", "freepik", "creative_market",
            "redbubble", "teepublic", "etsy"} <= slugs


def test_rules_have_provenance():
    for p in platforms():
        bundle = rules_for(p["slug"])
        for r in bundle["rules"]:
            assert r["source_url"], f"{r['id']} missing source_url"
            assert r["verification_status"] in {"verified", "needs_review", "changed", "unavailable"}


def test_embedded_raster_blocks_readiness():
    bundle = rules_for("adobe_stock")
    findings = evaluate_platform(bundle, _ctx(embedded=True))
    readiness = compute_readiness(findings, outcome_count=0)
    assert readiness.has_blocker is True
    assert readiness.score <= 25


def test_clean_vector_is_ready():
    bundle = rules_for("adobe_stock")
    findings = evaluate_platform(bundle, _ctx())
    readiness = compute_readiness(findings, outcome_count=0)
    assert readiness.has_blocker is False
    assert readiness.score >= 55


def test_opportunity_is_insufficient_without_connectors():
    opp = assess_opportunity("download_potential", "microstock", "flower", ["flower"])
    assert opp.score is None
    assert opp.is_probability is False
    assert "Insufficient" in opp.note or opp.coverage == 0.0


def test_probability_disabled_by_default():
    model = ApprovalProbabilityModel()
    res = model.predict("adobe_stock", {}, outcome_count=5000)
    assert res.available is False
    assert res.probability is None


def test_calibration_gate_rejects_small_sample():
    rep = evaluate_calibration(probs=[0.5] * 10, labels=[0, 1] * 5,
                               group_ids=list(range(10)))
    assert rep.passes_gate is False
