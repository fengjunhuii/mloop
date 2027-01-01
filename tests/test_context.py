"""TASK-7 B1-B3: estimation, threshold, compaction (offline FakeModelClient)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))

from fake_provider import FakeModelClient, text_response

from mloop.context import (
    IMAGE_TOKENS,
    Compactor,
    CompactResult,
    drop_orphan_tool_results,
    estimate_message_tokens,
    estimate_messages_tokens,
    estimate_text_tokens,
    should_compact,
)
from mloop.messages import ImagePart, Message, ToolCallPart, ToolResultPart

# ---------------------------------------------------------------- B1 estimation


def test_b1_latin_is_about_chars_over_four() -> None:
    assert estimate_text_tokens("abcdefgh") == 2  # 8 chars / 4
    assert estimate_text_tokens("ab") == 1  # ceil(0.5)


def test_b1_cjk_is_about_chars_over_one_point_five() -> None:
    assert estimate_text_tokens("你好世界你好") == 4  # 6 / 1.5


def test_b1_mixed_buckets_by_character_class() -> None:
    # "abc" -> ceil(3/4)=1 ; "你好" -> ceil(2/1.5)=2 ; combined buckets then ceil
    assert estimate_text_tokens("abc你好") == 3  # 3/4 + 2/1.5 = 0.75 + 1.33 -> ceil 3


def test_b1_image_counts_flat_768() -> None:
    image = ImagePart(data="aGVsbG8=")
    message = Message.user_with_images("look", [image])
    assert estimate_message_tokens(message) == estimate_text_tokens("look") + IMAGE_TOKENS


def test_b1_empty_text_zero() -> None:
    assert estimate_text_tokens("") == 0


def test_b1_messages_sum_and_tool_parts_counted() -> None:
    call = Message(
        role="assistant",
        parts=(ToolCallPart(id="c1", name="f", arguments={"key": "值值"}),),
    )
    result = Message.tool_result("c1", "hello world")
    total = estimate_messages_tokens([call, result])
    assert total == estimate_text_tokens(str({"key": "值值"})) + estimate_text_tokens("hello world")


# ---------------------------------------------------------------- B2 threshold


def test_b2_should_compact_triggers_at_seventy_percent() -> None:
    message = Message.user("a" * 280)  # 280/4 = 70 tokens
    assert should_compact([message], max_tokens=100) is True  # 70 >= 70
    assert should_compact([message], max_tokens=101) is False  # 70 < 70.7
    assert should_compact([], max_tokens=100) is False


def test_b2_should_compact_nonpositive_window_is_false() -> None:
    assert should_compact([Message.user("x")], max_tokens=0) is False


# ---------------------------------------------------------------- B3 compaction


def _long_conversation() -> list[Message]:
    messages = [Message.system("system prompt"), Message.user("first task")]
    for i in range(6):
        messages.append(
            Message(
                role="assistant",
                parts=(ToolCallPart(id=f"c{i}", name="run", arguments={"i": i}),),
            )
        )
        messages.append(Message.tool_result(f"c{i}", f"result {i} " + "x" * 50))
        messages.append(Message.assistant_text(f"analysis {i} " + "y" * 40))
    return messages


def test_b3_compact_keeps_head_adds_summary_keeps_tail() -> None:
    fake = FakeModelClient(responses=[text_response("middle summary")])
    compactor = Compactor(fake, keep_head=2, keep_tail=6)
    messages = _long_conversation()
    result = compactor.compact(messages)
    assert isinstance(result, CompactResult)
    assert result.summary_text == "middle summary"
    assert result.compacted_count == len(messages) - 2 - 6
    new_messages = result.messages
    assert new_messages[0] == messages[0]  # system head kept
    assert new_messages[1] == messages[1]  # first user kept
    assert any(m.text().startswith("[compacted context summary]") for m in new_messages)
    assert fake.requests[0].tools == []  # summarizer call carries no tools
    assert len(new_messages) < len(messages)


def test_b3_tail_never_starts_on_tool_result() -> None:
    fake = FakeModelClient(responses=[text_response("s")])
    compactor = Compactor(fake, keep_head=2, keep_tail=1)
    messages = _long_conversation()
    result = compactor.compact(messages)
    tail = result.messages[-(compactor._keep_tail + 1) :]
    first = tail[0]
    assert first.role != "tool"
    assert not any(isinstance(p, ToolResultPart) for p in first.parts)


def test_b3_compact_small_conversation_is_noop() -> None:
    fake = FakeModelClient()
    compactor = Compactor(fake)
    small = [Message.system("s"), Message.user("u")]
    result = compactor.compact(small)
    assert result.messages == small
    assert result.summary_text is None
    assert len(fake.requests) == 0


def test_b3_orphan_tool_result_removed_when_pair_split() -> None:
    # call lives in the summarized middle; only its result survives in the tail
    orphan = Message.tool_result("c-lost", "result of a summarized call")
    tail = [Message.assistant_text("final answer")]
    messages = [Message.system("s"), Message.user("u"), Message.assistant_text("mid"), orphan, *tail]
    fake = FakeModelClient(responses=[text_response("sum")])
    compactor = Compactor(fake, keep_head=2, keep_tail=2)
    result = compactor.compact(messages)
    assert all(m.role != "tool" for m in result.messages)


def test_b3_orphan_removal_standalone_keeps_intact_pairs() -> None:
    call = Message(
        role="assistant",
        parts=(ToolCallPart(id="ok", name="f", arguments={}),),
    )
    result = Message.tool_result("ok", "fine")
    orphan = Message.tool_result("ghost", "no call for me")
    kept = drop_orphan_tool_results([call, result, orphan])
    assert [m.role for m in kept] == ["assistant", "tool"]
    assert kept[1].parts[0].call_id == "ok"
    # dangling call (no result) is dropped too, for wire validity
    dangling = Message(role="assistant", parts=(ToolCallPart(id="dangling", name="g", arguments={}),))
    kept2 = drop_orphan_tool_results([dangling, Message.user("hi")])
    assert [m.role for m in kept2] == ["user"]


# ------------------------------------------------- AC-M4-8 B1 placeholder lines


def test_ac_m4_8_summarize_transcript_keeps_tool_result_placeholders() -> None:
    fake = FakeModelClient(responses=[text_response("sum")])
    compactor = Compactor(fake, keep_head=1, keep_tail=2)
    messages = [
        Message.system("s"),
        Message.user("task " + "x" * 60),
        Message(role="assistant", parts=(ToolCallPart(id="c9", name="grep", arguments={"q": "x"}),)),
        Message.tool_result("c9", "RAW RESULT BODY " + "y" * 60),
        Message.assistant_text("after tool"),
        Message.user("done question " + "z" * 60),
    ]
    result = compactor.compact(messages)
    assert result.summary_text == "sum"
    transcript = fake.requests[0].messages[0].text()
    assert "[tool result omitted: grep]" in transcript
    # the raw tool body is not copied into the transcript - only the line remains
    assert "RAW RESULT BODY" not in transcript


def test_ac_m4_8_placeholder_falls_back_to_call_id_when_call_outside_middle() -> None:
    # the tool call lives in the head window, only its result lands in the middle
    fake = FakeModelClient(responses=[text_response("sum")])
    compactor = Compactor(fake, keep_head=2, keep_tail=1)
    head_call = Message(role="assistant", parts=(ToolCallPart(id="c-head", name="grep", arguments={}),))
    messages = [
        Message.system("s"),
        head_call,
        Message.tool_result("c-head", "body " + "y" * 60),
        Message.assistant_text("after tool " + "x" * 60),
        Message.user("tail question " + "z" * 60),
    ]
    result = compactor.compact(messages)
    assert result.summary_text is not None
    transcript = fake.requests[0].messages[0].text()
    assert "[tool result omitted: c-head]" in transcript
