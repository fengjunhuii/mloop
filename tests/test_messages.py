"""TASK-1 B1/B4: message model behaviors."""

import pytest

from mloop.messages import (
    ImagePart,
    Message,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)


def test_convenience_builders_set_roles_and_parts() -> None:
    assert Message.system("s").role == "system"
    assert Message.user("u").parts == (TextPart("u"),)
    assistant = Message.assistant_text("a")
    assert assistant.role == "assistant"
    result = Message.tool_result("c1", "out", is_error=True)
    assert result.role == "tool"
    assert result.parts[0] == ToolResultPart("c1", "out", is_error=True)


def test_internal_messages_are_hidden() -> None:
    internal = Message.internal("scratch")
    assert internal.hidden is True
    assert internal.role == "user"


def test_user_with_images() -> None:
    image = ImagePart(url="https://example.com/cat.png")
    message = Message.user_with_images("what is this", [image])
    assert message.parts == (TextPart("what is this"), image)


def test_image_part_requires_exactly_one_source() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        ImagePart()
    with pytest.raises(ValueError, match="exactly one"):
        ImagePart(url="https://a", data="base64data")
    ImagePart(data="base64data")  # valid


def test_tool_call_arguments_are_structured() -> None:
    call = ToolCallPart(id="t1", name="read_file", arguments={"path": "a.txt"})
    assert call.arguments == {"path": "a.txt"}
    assert isinstance(call.arguments, dict)


def test_text_helper_concatenates_only_text_parts() -> None:
    message = Message(
        role="assistant",
        parts=(TextPart("hello "), ToolCallPart(id="t", name="x", arguments={}), TextPart("world")),
    )
    assert message.text() == "hello world"


def test_messages_are_immutable() -> None:
    message = Message.user("u")
    with pytest.raises(AttributeError):
        message.role = "assistant"  # type: ignore[misc]
