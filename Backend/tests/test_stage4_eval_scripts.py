from benchmarks.scripts.eval_agent import run_agent_evaluation
from benchmarks.scripts.eval_rag import run_rag_evaluation


def test_run_rag_evaluation_offline():
    report = run_rag_evaluation()
    assert report["gemini_api_calls"] == 0
    ext = report["extraction_and_chunking"]
    assert ext["documents_processed"] == 3
    assert ext["total_pages_extracted"] == 7
    assert ext["total_chunks_generated"] >= 7
    assert ext["all_page_metadata_preserved"] is True

    assert report["pgvector_retrieval"]["skipped"] is True

    qa = report["qa_grounded_handling"]
    assert qa["mode"] == "mocked_llm_offline"
    assert qa["passed"] == qa["total_cases"]
    assert qa["pass_rate"] == 1.0


def test_run_agent_evaluation_offline():
    report = run_agent_evaluation()
    assert report["gemini_api_calls"] == 0
    assert report["mode"] == "offline_fake_llm"

    ov = report["overall"]
    assert ov["scenarios_evaluated"] == 7
    assert ov["avg_tool_precision"] == 1.0
    assert ov["avg_tool_recall"] == 1.0
    assert ov["all_reports_valid"] is True
    assert ov["all_readonly_invariants_preserved"] is True

    ctrl = report["execution_controls"]
    assert ctrl["max_tool_calls_enforced"] is True
    assert ctrl["max_steps_enforced"] is True
