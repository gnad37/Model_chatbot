"""Tests for numeric/unit checker and 4-layer Verification Workflow."""

from __future__ import annotations

from pathlib import Path

from src.config import Settings
from src.retrieval.embeddings import EmbeddingEngine
from src.retrieval.index_store import CorpusIndex
from src.verification.nli_checker import NLIChecker
from src.verification.numeric_checker import check_claim_numbers
from src.verification.verifier import VerificationWorkflow


def _build_verifier(tmp_path: Path) -> VerificationWorkflow:
    settings = Settings(
        embedding_backend="tfidf_svd",
        nli_backend="heuristic",
        index_dir=tmp_path / "idx",
    )
    index = CorpusIndex(settings=settings, embedding_engine=EmbeddingEngine(backend="tfidf_svd"))
    index.build_from_corpus(save=False)
    return VerificationWorkflow(index=index, settings=settings, nli_checker=NLIChecker(backend="heuristic"))


def test_numeric_unit_equivalence_and_mismatch():
    evidence = ["Cấu hình Q4_K_M tiêu thụ 4.8 GB VRAM, TTFT đạt 1.5 s và tốc độ 38.4 tok/s."]

    # 1.5 s == 1500 ms -> valid convertible equivalence
    st_ok, issues_ok = check_claim_numbers("TTFT đạt 1500 ms và tốc độ 38.4 tok/s.", evidence)
    assert st_ok == "MATCH"
    assert issues_ok == []

    # Unit mismatch: 215 ms vs 215 s
    st_unit, issues_unit = check_claim_numbers("TTFT đạt 215 s.", ["TTFT đạt 215 ms."])
    assert st_unit == "UNIT_MISMATCH"
    assert issues_unit[0].issue_type == "UNIT_MISMATCH"

    # Value mismatch: 4.8 GB vs 8.4 GB
    st_val, issues_val = check_claim_numbers("VRAM tiêu thụ 8.4 GB.", evidence)
    assert st_val == "MISMATCH"
    assert issues_val[0].issue_type == "VALUE_MISMATCH"


def test_verification_workflow_catches_errors_and_verifies_truth(tmp_path: Path):
    verifier = _build_verifier(tmp_path)

    # 1. Accurate claim citing DOC02_C02
    ok_text = "Cấu hình Q4_K_M chiếm 4.8 GB VRAM, đạt TTFT 215 ms và tốc độ 38.4 tok/s với suy giảm độ chính xác 1.9% [DOC02_C02]."
    claims_ok, _ = verifier.verify_report(ok_text)
    assert len(claims_ok) == 1
    assert claims_ok[0].status == "VERIFIED"
    assert claims_ok[0].citation_valid is True
    assert claims_ok[0].numeric_status == "MATCH"

    # 2. Unit mismatch: 215 s instead of 215 ms
    unit_err_text = "Cấu hình Q4_K_M có độ trễ token đầu TTFT lên tới 215 s [DOC02_C02]."
    claims_unit, _ = verifier.verify_report(unit_err_text)
    assert claims_unit[0].status == "ERROR"
    assert "G2_Unit_Mismatch" in claims_unit[0].error_codes

    # 3. Numeric error: 99.9% instead of 1.9%
    num_err_text = "Cấu hình Q4_K_M bị suy giảm độ chính xác tới 99.9% trên RTX 3050 [DOC02_C02]."
    claims_num, _ = verifier.verify_report(num_err_text)
    assert claims_num[0].status == "ERROR"
    assert "G1_Intrinsic_Numeric_Error" in claims_num[0].error_codes

    # 4. Broken citation ID
    broken_text = "Cấu hình đạt 38.4 tok/s [DOC99_C99]."
    claims_brk, _ = verifier.verify_report(broken_text)
    assert claims_brk[0].status == "ERROR"
    assert "G5_Broken_Or_Missing_Citation" in claims_brk[0].error_codes

    # 5. Misattribution: DOC02 Q4_K_M fact wrongly cited as DOC13_C01
    mis_text = "Cấu hình Q4_K_M chiếm 4.8 GB VRAM, đạt TTFT 215 ms và tốc độ 38.4 tok/s với suy giảm độ chính xác 1.9% [DOC13_C01]."
    claims_mis, _ = verifier.verify_report(mis_text)
    assert claims_mis[0].status == "ERROR"
    assert "G4_Misattribution" in claims_mis[0].error_codes
    assert claims_mis[0].suggested_chunk_id == "DOC02_C02"

    # 6. Multi-citation inside single brackets: [DOC02_C02, DOC02_C01]
    multi_text = "Cấu hình Q4_K_M dùng 4.8 GB VRAM và đạt 38.4 tok/s cho GPU 6 GB [DOC02_C02, DOC02_C01]."
    claims_multi, _ = verifier.verify_report(multi_text)
    assert claims_multi[0].citation_valid is True
    assert claims_multi[0].cited_ids == ["DOC02_C02", "DOC02_C01"]
    assert claims_multi[0].status == "VERIFIED"

    # 7. Post-period citation tag must stay attached to the sentence
    post_period_text = "Gemini 2.5 Flash đạt 86.4% VMLU, độ trung thực RAG 91.2% và chi phí $0.15/1M tokens. [DOC01_C02] Ngoài ra, GPT-4o-mini đạt 84.8% VMLU. [DOC01_C02]"
    claims_pp, _ = verifier.verify_report(post_period_text)
    assert len(claims_pp) == 2
    assert all(cl.citation_valid and cl.cited_ids == ["DOC01_C02"] for cl in claims_pp)
