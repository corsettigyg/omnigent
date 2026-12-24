"""Server handlers an extension page reaches through ``server.call``."""

from __future__ import annotations

import functools
import importlib
import json
import re
from collections.abc import Callable
from typing import Any

from omnigent.extensions.api import ExtensionCall

# Matches the 64 KiB budget the browser host enforces on extension messages.
MAX_CALL_RESULT_BYTES = 64 * 1024
CALL_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")

ExtensionCallHandler = Callable[[ExtensionCall], Any]

_ENCODER = json.JSONEncoder(allow_nan=False, ensure_ascii=False, separators=(",", ":"))


@functools.cache
def resolve_call_handler(package: str, entrypoint: str) -> ExtensionCallHandler:
    """Import the handler a manifest declares, from the package its distribution owns.

    :param package: The top-level import package the distribution owns.
    :param entrypoint: A validated ``module:function`` entrypoint.
    :raises ImportError: If the module cannot be imported.
    :raises AttributeError: If the module has no such function.
    """
    module_name, _, attribute = entrypoint.partition(":")
    return getattr(importlib.import_module(f"{package}.{module_name}"), attribute)


def encode_call_result(result: Any) -> str:
    """Encode a handler result as compact JSON, stopping once it exceeds the budget.

    :raises TypeError: If the result is not JSON-serializable.
    :raises ValueError: If it holds NaN or infinity, or exceeds the size limit.
    """
    chunks: list[str] = []
    size = 0
    for chunk in _ENCODER.iterencode(result):
        size += len(chunk.encode())
        if size > MAX_CALL_RESULT_BYTES:
            raise ValueError("server handler result exceeds the size limit")
        chunks.append(chunk)
    return "".join(chunks)
