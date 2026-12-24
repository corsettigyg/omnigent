"""Server handlers installed by the extension call route tests."""

from __future__ import annotations

import threading

from omnigent.extensions import ExtensionCall, ExtensionCallError

# ``hold`` calls report in through ``entered`` and wait on ``release``.
entered = threading.Semaphore(0)
release = threading.Event()


def handle(call: ExtensionCall) -> object:
    """Answer one call by name, so each test picks the behaviour it needs."""
    if call.name == "echo":
        return {"user": call.user_id, "extension": call.extension_id, "params": dict(call.params)}
    if call.name == "refuse":
        raise ExtensionCallError("not your row", code="forbidden")
    if call.name == "invalid":
        raise ExtensionCallError("id must be a number")
    if call.name == "missing":
        raise ExtensionCallError("no such row", code="not_found")
    if call.name == "odd-code":
        raise ExtensionCallError("odd", code="teapot")  # pyrefly: ignore[bad-argument-type]
    if call.name == "boom":
        raise RuntimeError("warehouse password is hunter2")
    if call.name == "unserializable":
        return {"value": object()}
    if call.name == "huge":
        return {"blob": "x" * (70 * 1024)}
    if call.name == "hold":
        entered.release()
        release.wait(timeout=10)
        return "released"
    raise ExtensionCallError("unknown call", code="not_found")
