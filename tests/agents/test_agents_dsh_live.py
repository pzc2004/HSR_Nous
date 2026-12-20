from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

from hsr_nous.agents import cli
from hsr_nous.research.permissions import open_research_gateway
from hsr_nous.research.schema import EvidenceLink, canonical_json
from tests._dsh_live import _MessagesHandler, _contains_tool_result
from tests._research_builders import make_demo_contract


def test_real_dsh_mcp_and_simulator_with_isolated_model_gateway(tmp_path):
    contract = make_demo_contract()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MessagesHandler)
    server.contract = contract
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    root = tmp_path / "research"
    try:
        result, investigation, submission = cli.run_contract(
            contract,
            root=root,
            timeout_s=120,
            model_env={
                "HSR_NOUS_LLM_AGENTS_API_KEY": "test-placeholder",
                "HSR_NOUS_LLM_AGENTS_API_BASE": f"http://127.0.0.1:{server.server_port}",
            },
            use_openai=False,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert result.returncode == 0, result.stderr
    assert investigation.status == "completed"
    assert submission.status == "accepted"
    assert result.final_text == "Use the host-verified report."
    calls = [event for event in result.events if event.get("type") == "tool_call"]
    assert len(calls) == 1
    assert calls[0]["tool"] == "mcp__nous__submit_claim"
    assert calls[0]["input"] == {"contract_json": canonical_json(contract)}
    assert len(server.requests) == 2
    assert _contains_tool_result(server.requests[1]["messages"])

    report = submission.report
    link = report["evidence"]["drilldown"][0]["events"][0]
    resolved = open_research_gateway(root).resolve_evidence(
        EvidenceLink.from_dict(link)
    )
    assert resolved["kind"] == "event"
