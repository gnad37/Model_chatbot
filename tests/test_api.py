"""FastAPI TestClient integration tests with isolated temporary output directories."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.api.app import create_app
from src.config import Settings


def _make_isolated_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        llm_provider="local_extractive",
        embedding_backend="tfidf_svd",
        nli_backend="heuristic",
        index_dir=tmp_path / "index",
        logs_dir=tmp_path / "logs",
        reports_dir=tmp_path / "reports",
        charts_dir=tmp_path / "charts",
        runtime_reports_dir=tmp_path / "reports",
        runtime_charts_dir=tmp_path / "charts",
        upload_corpus_dir=tmp_path / "uploads",
        survey_output_dir=tmp_path / "survey_out",
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_health_corpus_and_compare_endpoints(tmp_path: Path):
    client = _make_isolated_client(tmp_path)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert h["status"] == "ok"
    assert h["doc_count"] >= 20
    assert h["chunk_count"] >= 50

    r_corpus = client.get("/api/corpus")
    assert r_corpus.status_code == 200
    assert len(r_corpus.json()["documents"]) >= 20

    r_cmp = client.post(
        "/api/generate/compare",
        json={"query": "So sánh độ trễ và VRAM của Q4_K_M và FP16 trên GPU 6GB"},
    )
    assert r_cmp.status_code == 200
    data = r_cmp.json()
    assert data["baseline"]["pipeline_name"] == "baseline"
    assert data["proposed"]["pipeline_name"] == "proposed"
    assert len(data["evidence_map"]) > 0
    assert data["proposed"]["metrics"]["traceability_score"] > data["baseline"]["metrics"]["traceability_score"]


def test_verify_and_survey_endpoints(tmp_path: Path):
    client = _make_isolated_client(tmp_path)

    r_ver = client.post(
        "/api/verify",
        json={"report_text": "Cấu hình Q4_K_M có độ trễ TTFT là 215 s [DOC02_C02]."},
    )
    assert r_ver.status_code == 200
    v = r_ver.json()
    assert v["claims"][0]["status"] == "ERROR"
    assert "G2_Unit_Mismatch" in v["claims"][0]["error_codes"]

    r_scn = client.get("/api/survey/scenarios?randomize=false")
    assert r_scn.status_code == 200
    scenarios = r_scn.json()
    assert len(scenarios) == 5
    scn0 = scenarios[0]

    payload = {
        "participant_id": "TEST_SV_01",
        "role_group": "student_it_ai",
        "scenario_id": scn0["scenario_id"],
        "shown_as_a": scn0["shown_as_a"],
        "shown_as_b": scn0["shown_as_b"],
        "mttv_a_seconds": 310.0,
        "mttv_b_seconds": 145.0,
        "claims_a": [{"claim_id": c["claim_id"], "user_label": "accurate"} for c in scn0["version_a_claims"]],
        "claims_b": [{"claim_id": c["claim_id"], "user_label": "accurate"} for c in scn0["version_b_claims"]],
        "rubric_a": {"quality": 3, "accuracy": 3, "traceability": 2},
        "rubric_b": {"quality": 5, "accuracy": 5, "traceability": 5},
        "verification_workflow_helpfulness": 5,
        "cognitive_load_reduction": 4,
        "trust_in_system": 5,
        "preferred_version": "B",
        "open_feedback": "Truy vết rất nhanh",
    }
    r_sub = client.post("/api/survey/submit", json=payload)
    assert r_sub.status_code == 200
    sub_data = r_sub.json()
    assert sub_data["status"] == "saved"
    assert sub_data["total_submissions"] == 1
    assert (tmp_path / "survey_out" / "survey_responses.csv").exists()


def test_vercel_entrypoint_and_serverless_tmp_paths(monkeypatch, tmp_path: Path):
    import tempfile
    from api.index import app as vercel_app

    vclient = TestClient(vercel_app)
    assert vclient.get("/").status_code == 200
    assert vclient.get("/static/styles.css").status_code == 200
    assert vclient.get("/static/app.js").status_code == 200
    assert vclient.get("/charts/chart_1_three_pillars.png").status_code == 200
    assert vclient.get("/api/health").status_code == 200
    r_exp = vclient.get("/api/experiments/summary")
    assert r_exp.status_code == 200
    assert r_exp.json()["available"] is True

    # Simulated Vercel-rewritten requests (?__vpath=...)
    assert vclient.get("/api/index.py?__vpath=").status_code == 200
    r_vh = vclient.get("/api/index.py?__vpath=api/health")
    assert r_vh.status_code == 200
    assert r_vh.json()["status"] == "ok"
    assert vclient.get("/api/index.py?__vpath=static/app.js").status_code == 200
    r_vs = vclient.get("/api/index.py?__vpath=api/survey/scenarios&randomize=false")
    assert r_vs.status_code == 200
    assert len(r_vs.json()) == 5

    # Simulate VERCEL=1 with isolated temp directory
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    v_settings = Settings(
        llm_provider="local_extractive",
        embedding_backend="tfidf_svd",
        nli_backend="heuristic",
    )
    v_settings.ensure_directories()

    assert v_settings.index_dir == tmp_path / "model_knnn" / "index"
    assert v_settings.upload_corpus_dir == tmp_path / "model_knnn" / "uploads"
    assert v_settings.upload_corpus_dir != v_settings.corpus_dir

    sim_client = TestClient(create_app(settings=v_settings))
    assert sim_client.get("/api/experiments/summary").json()["available"] is True
    assert sim_client.post(
        "/api/verify",
        json={"report_text": "Cấu hình Q4_K_M có độ trễ TTFT là 215 s [DOC02_C02]."},
    ).status_code == 200

    up = sim_client.post(
        "/api/corpus/upload",
        files={"file": ("vercel_test.md", b"# Test Upload\n\n## 1. Note\nThroughput 999 req/s.\n", "text/markdown")},
    )
    assert up.status_code == 200
    assert up.json()["doc_count"] >= 21
    assert any((tmp_path / "model_knnn" / "uploads").glob("*vercel_test.md"))
    assert not any(v_settings.corpus_dir.glob("*vercel_test.md"))
