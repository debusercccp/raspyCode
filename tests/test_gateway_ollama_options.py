import json
from unittest.mock import patch

import httpx
import pytest

from raspyCode.core.event_bus import EventBus
from raspyCode.core.events import StatusEvent
from raspyCode.services import llm_gateway_service as gw_mod
from raspyCode.services.hardware import WSL_NVIDIA_SMI, HardwareDetectionService
from raspyCode.services.llm_gateway_service import LLMGatewayService


def _gateway_with_stream(chunks: list[dict], captured: list[dict]) -> tuple[LLMGatewayService, EventBus]:
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        body = "\n".join(json.dumps(c) for c in chunks) + "\n"
        return httpx.Response(200, text=body)

    bus = EventBus()
    gw = LLMGatewayService(bus, pi_ip="127.0.0.1", model="test-model", tool_schemas=[])
    gw._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gw.history.append({"role": "user", "content": "ciao"})
    return gw, bus


@pytest.mark.asyncio
async def test_payload_sets_num_ctx_and_disables_think():
    captured: list[dict] = []
    gw, _ = _gateway_with_stream(
        [{"message": {"content": "ok"}, "done": True}], captured
    )
    await gw._converse()

    assert captured[0]["think"] is False
    assert captured[0]["options"]["num_ctx"] == gw_mod.OLLAMA_NUM_CTX
    assert gw_mod.OLLAMA_NUM_CTX >= 8192


@pytest.mark.asyncio
async def test_thinking_tokens_publish_single_status():
    captured: list[dict] = []
    gw, bus = _gateway_with_stream(
        [
            {"message": {"thinking": "hmm"}},
            {"message": {"thinking": " ancora"}},
            {"message": {"content": "risposta"}, "done": True},
        ],
        captured,
    )
    q = bus.subscribe()
    await gw._converse()

    events = []
    while not q.empty():
        events.append(q.get_nowait())
    thinking = [e for e in events if isinstance(e, StatusEvent) and "ragionando" in e.text]
    assert len(thinking) == 1
    assert gw.history[-1] == {"role": "assistant", "content": "risposta"}


def test_read_timeout_allows_slow_hardware():
    assert gw_mod.OLLAMA_HTTP_TIMEOUT.read >= 600


def test_env_helpers_fall_back_on_invalid_values(monkeypatch):
    monkeypatch.setenv("RASPY_NUM_CTX", "abc")
    assert gw_mod._env_int("RASPY_NUM_CTX", 8192) == 8192
    monkeypatch.setenv("RASPY_OLLAMA_TIMEOUT", "30")
    assert gw_mod._env_float("RASPY_OLLAMA_TIMEOUT", 900.0) == 30.0


@pytest.mark.asyncio
async def test_hardware_detect_nvidia_in_wsl_path():
    async def mock_check(binary: str) -> bool:
        return binary == WSL_NVIDIA_SMI

    with patch.object(HardwareDetectionService, "_check", side_effect=mock_check):
        assert await HardwareDetectionService.detect() == "GPU_NVIDIA_CUDA"


@pytest.mark.asyncio
async def test_tool_result_reaches_gateway_while_conversation_runs(monkeypatch):
    """Regressione: run() bloccato in _converse non consegnava i ToolResultEvent."""
    import asyncio

    from raspyCode.core.events import (
        AssistantTokenEvent,
        LLMToolCallEvent,
        ToolResultEvent,
        UserMessageEvent,
    )

    monkeypatch.setattr(gw_mod, "GATEWAY_TOOL_TIMEOUT_SECONDS", 2.0)
    responses = [
        [{"message": {"tool_calls": [{"id": "t1", "function": {
            "name": "biotoolkit_gc_content", "arguments": {"args": ["GGCC"]}}}]}, "done": True}],
        [{"message": {"content": "GC = 100%"}, "done": True}],
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        chunks = responses.pop(0)
        return httpx.Response(200, text="\n".join(json.dumps(c) for c in chunks) + "\n")

    bus = EventBus()
    gw = LLMGatewayService(bus, pi_ip="127.0.0.1", model="test-model", tool_schemas=[])
    gw._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    executor_q = bus.subscribe()
    watch = bus.subscribe()

    async def fake_executor():
        while True:
            ev = await executor_q.get()
            if isinstance(ev, LLMToolCallEvent):
                await bus.publish(ToolResultEvent(
                    call_id=ev.call_id, tool_name=ev.tool_name, result_output="GC: 100%"))

    tasks = [asyncio.create_task(gw.run()), asyncio.create_task(fake_executor())]
    await bus.publish(UserMessageEvent(sender_name="t", content="gc di GGCC"))

    async def wait_done():
        while True:
            ev = await watch.get()
            if isinstance(ev, AssistantTokenEvent) and ev.done:
                return

    await asyncio.wait_for(wait_done(), timeout=1.5)
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)

    tool_msgs = [m for m in gw.history if m.get("role") == "tool"]
    assert tool_msgs and tool_msgs[0]["content"] == "GC: 100%"
