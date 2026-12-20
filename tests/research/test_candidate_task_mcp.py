from __future__ import annotations

import anyio
from mcp import ClientSession
from mcp.client.stdio import stdio_client

from hsr_nous.research.schema import canonical_json
from tests._research_builders import (
    make_action_value_proposals,
    make_action_value_space,
    make_candidate_proposals,
    make_candidate_space,
)
from tests.research.test_research_mcp import _payload, _server_parameters


async def _wait_terminal(session, task_id):
    cursor = ""
    events = []
    for _ in range(300):
        waited = _payload(await session.call_tool(
            "wait_candidate_task",
            {"task_id": task_id, "after_event_id": cursor, "timeout_s": 1},
        ))
        if waited["events"]:
            events.extend(waited["events"])
            cursor = waited["events"][-1]["event_id"]
        status = waited["task"]["status"]
        if (status in {"completed", "failed", "cancelled"}
                and any(event["kind"] == status for event in events)):
            return {**waited, "events": events}
    raise AssertionError("candidate task did not finish with a terminal event")


def test_wait_terminal_drains_event_and_preserves_incremental_history():
    responses = iter([
        {
            "task": {"status": "running"},
            "events": [{"event_id": "event-1", "kind": "candidate_finished"}],
        },
        {
            "task": {"status": "completed", "completed_runs": 192},
            "events": [],
        },
        {
            "task": {"status": "completed", "completed_runs": 192},
            "events": [{"event_id": "event-2", "kind": "completed"}],
        },
    ])

    class Result:
        isError = False

        def __init__(self, payload):
            self.structuredContent = {"result": payload}

    class Session:
        def __init__(self):
            self.cursors = []

        async def call_tool(self, name, arguments):
            assert name == "wait_candidate_task"
            self.cursors.append(arguments["after_event_id"])
            return Result(next(responses))

    async def scenario():
        session = Session()
        completed = await _wait_terminal(session, "task-1")
        assert completed["task"]["status"] == "completed"
        assert [event["event_id"] for event in completed["events"]] == [
            "event-1", "event-2",
        ]
        assert session.cursors == ["", "event-1", "event-1"]

    anyio.run(scenario)


def test_mcp_candidate_task_start_query_cancel_resume_and_notify(tmp_path):
    space = make_candidate_space(values=(600.0, 550.0, 500.0))
    proposals = make_candidate_proposals(space, values=(600.0, 550.0, 500.0))

    async def scenario():
        async with stdio_client(_server_parameters(tmp_path)) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                started = _payload(await session.call_tool(
                    "start_candidate_proposals",
                    {
                        "candidate_space_json": canonical_json(space),
                        "candidate_proposals_json": canonical_json(proposals),
                    },
                ))
                task_id = started["candidate_task_id"]
                assert started["status"] in {"queued", "running", "cancel_requested"}
                queried = _payload(await session.call_tool(
                    "read_candidate_task", {"task_id": task_id}
                ))
                assert queried["task"]["total_runs"] == 192

                cancelled_request = _payload(await session.call_tool(
                    "cancel_candidate_task", {"task_id": task_id}
                ))
                assert cancelled_request["status"] in {"cancel_requested", "cancelled"}
                cancelled = await _wait_terminal(session, task_id)
                assert cancelled["task"]["status"] == "cancelled"
                assert cancelled["task"]["report_id"] is None

                resumed = _payload(await session.call_tool(
                    "resume_candidate_task", {"task_id": task_id}
                ))
                assert resumed["task"]["attempt"] == 2
                completed = await _wait_terminal(session, task_id)
                assert completed["task"]["status"] == "completed"
                assert completed["task"]["completed_runs"] == 192
                assert any(event["kind"] == "completed" for event in completed["events"])

                duplicate = _payload(await session.call_tool(
                    "start_candidate_proposals",
                    {
                        "candidate_space_json": canonical_json(space),
                        "candidate_proposals_json": canonical_json(proposals),
                    },
                ))
                assert duplicate["candidate_task_id"] == task_id
                assert duplicate["task"]["attempt"] == 2
                report = _payload(await session.call_tool(
                    "read_candidate_set_report",
                    {
                        "candidate_set_id": completed["task"]["candidate_set_id"],
                        "report_id": completed["task"]["report_id"],
                    },
                ))
                assert report["report_id"] == completed["task"]["report_id"]

    anyio.run(scenario)


def test_mcp_multi_edit_action_value_task(tmp_path):
    space = make_action_value_space()
    proposals = make_action_value_proposals(space)

    async def scenario():
        async with stdio_client(_server_parameters(tmp_path)) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                started = _payload(await session.call_tool(
                    "start_candidate_proposals",
                    {
                        "candidate_space_json": canonical_json(space),
                        "candidate_proposals_json": canonical_json(proposals),
                    },
                ))
                assert started["status"] in {"queued", "running", "completed"}
                completed = await _wait_terminal(session, started["candidate_task_id"])
                assert completed["task"]["status"] == "completed"
                assert completed["task"]["completed_runs"] == 128
                report = _payload(await session.call_tool(
                    "read_candidate_set_report",
                    {
                        "candidate_set_id": completed["task"]["candidate_set_id"],
                        "report_id": completed["task"]["report_id"],
                    },
                ))
                assert report["selected"] == ["candidate-1"]
                assert report["candidates"][0]["dev"]["effect"] < 0
                assert report["candidates"][0]["holdout_adjusted"]["effect"] < 0
                candidate = report["candidates"][0]
                trial = _payload(await session.call_tool(
                    "read_report",
                    {"trial_id": candidate["trial_id"], "report_id": candidate["report_id"]},
                ))
                assert trial["claim"]["metric"]["metric_id"] == "action_value"

    anyio.run(scenario)
