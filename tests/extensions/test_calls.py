"""Tests for resolving and encoding extension server-call handlers."""

from __future__ import annotations

import pytest

from omnigent.extensions.calls import (
    MAX_CALL_RESULT_BYTES,
    encode_call_result,
    resolve_call_handler,
)


@pytest.fixture(autouse=True)
def _clear_handler_cache() -> None:
    resolve_call_handler.cache_clear()


def test_resolve_imports_the_function_from_the_package() -> None:
    handler = resolve_call_handler("tests.server.routes", "_extension_call_handlers:handle")

    assert handler.__name__ == "handle"


@pytest.mark.parametrize(
    ("entrypoint", "error"),
    [("no_such_module:handle", ImportError), ("_extension_call_handlers:nope", AttributeError)],
)
def test_resolve_raises_when_the_handler_is_missing(
    entrypoint: str, error: type[Exception]
) -> None:
    with pytest.raises(error):
        resolve_call_handler("tests.server.routes", entrypoint)


def test_encode_is_compact_json() -> None:
    assert encode_call_result({"a": [1, "é"]}) == '{"a":[1,"é"]}'


def test_encode_counts_utf8_bytes_of_the_compact_form() -> None:
    fits = {"text": "é" * (MAX_CALL_RESULT_BYTES // 2 - 20)}

    assert encode_call_result(fits)


def test_encode_stops_once_the_result_exceeds_the_budget() -> None:
    with pytest.raises(ValueError, match="size limit"):
        encode_call_result(["x" * 1024] * 65)


@pytest.mark.parametrize("result", [object(), {"value": float("nan")}])
def test_encode_rejects_what_json_cannot_carry(result: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        encode_call_result(result)
