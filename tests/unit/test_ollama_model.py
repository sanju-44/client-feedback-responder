import base64
import json
from collections.abc import Callable

import httpx
import pytest

from group_support_bot.adapters.ollama_model import OllamaModel
from group_support_bot.shared.errors import ReasonCode, RetryableError
from tests.unit.fakes import PNG_IMAGE


def model_answering(answer: Callable[[httpx.Request], httpx.Response]) -> OllamaModel:
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return OllamaModel(
        client, "http://model.test", "qwen3.5:4b", context_tokens=8192, description_tokens=160
    )


def refuse_connection(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused", request=request)


def chat_response(content: str) -> httpx.Response:
    return httpx.Response(
        200, json={"message": {"content": content}, "prompt_eval_count": 120, "eval_count": 8}
    )


async def test_model_must_choose_from_the_options_and_sees_the_message_as_text() -> None:
    requests: list[dict[str, object]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return chat_response('{"choice": "issue"}')

    choice = await model_answering(answer).choose("Sort it.", "It broke", ["issue", "other"])

    assert choice == "issue"
    (sent,) = requests
    assert sent["messages"] == [
        {"role": "system", "content": "Sort it."},
        {"role": "user", "content": "It broke"},
    ]
    assert '"enum": ["issue", "other"]' in json.dumps(sent["format"])


async def test_model_sees_the_image_and_its_description_has_a_limit() -> None:
    requests: list[dict[str, object]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return chat_response("An error page")

    assert await model_answering(answer).describe("Tell.", PNG_IMAGE) == "An error page"

    (sent,) = requests
    instructions, question = sent["messages"]  # type: ignore[misc]
    assert instructions == {"role": "system", "content": "Tell."}
    assert question["images"] == [base64.b64encode(PNG_IMAGE).decode()]
    assert sent["options"] == {"temperature": 0, "num_ctx": 8192, "num_predict": 160}
    assert "format" not in sent


async def test_written_answer_is_free_text_with_a_limit() -> None:
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return chat_response("Free from 100 euros.")

    written = await model_answering(answer).write("Explain.", "The code", max_tokens=50)

    assert written == "Free from 100 euros."
    sent = json.loads(requests[0].content)
    assert sent["options"]["num_predict"] == 50
    assert "format" not in sent


async def test_image_that_the_model_server_refuses_can_be_tried_again() -> None:
    with pytest.raises(RetryableError) as raised:
        await model_answering(lambda _: httpx.Response(400)).describe("Tell.", PNG_IMAGE)

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


@pytest.mark.parametrize("content", ["", "no json", "[]", '{"other_key": "issue"}'])
async def test_unusable_answer_can_be_tried_again(content: str) -> None:
    model = model_answering(lambda _: chat_response(content))

    with pytest.raises(RetryableError) as raised:
        await model.choose("Sort it.", "It broke", ["issue"])

    assert raised.value.reason is ReasonCode.MODEL_ANSWER_UNUSABLE


@pytest.mark.parametrize("answer", [refuse_connection, lambda _: httpx.Response(500)])
async def test_model_server_failure_can_be_tried_again(
    answer: Callable[[httpx.Request], httpx.Response],
) -> None:
    with pytest.raises(RetryableError) as raised:
        await model_answering(answer).choose("Sort it.", "It broke", ["issue"])

    assert raised.value.reason is ReasonCode.DEPENDENCY_UNAVAILABLE


async def test_loading_uses_the_same_context_size_as_answering() -> None:
    """With another size, Ollama would load the model a second time."""
    requests: list[dict[str, object]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return chat_response('{"choice": "issue"}')

    model = model_answering(answer)
    await model.load()
    await model.choose("Sort it.", "It broke", ["issue"])

    loading, answering = requests
    assert loading["messages"] == []
    options = answering["options"]
    assert isinstance(options, dict)
    assert loading["options"] == {"num_ctx": options["num_ctx"]}


async def test_failed_loading_can_be_tried_again() -> None:
    with pytest.raises(RetryableError):
        await model_answering(refuse_connection).load()
