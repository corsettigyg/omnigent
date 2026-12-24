import { beforeEach, describe, expect, it, vi } from "vitest";
import { callExtensionServer, parseServerCallParams } from "./serverCall";

const { authenticatedFetchMock } = vi.hoisted(() => ({ authenticatedFetchMock: vi.fn() }));
vi.mock("@/lib/identity", () => ({ authenticatedFetch: authenticatedFetchMock }));

beforeEach(() => authenticatedFetchMock.mockReset());

const signal = () => new AbortController().signal;
const request = { name: "list", params: {} };
const failure = (status: number, code: string, message: string) =>
  new Response(JSON.stringify({ error: { code, message } }), { status });

describe("parseServerCallParams", () => {
  it("accepts a valid name with optional object params", () => {
    expect(parseServerCallParams({ name: "list" })).toEqual({ name: "list", params: {} });
    expect(parseServerCallParams({ name: "delete-row", params: { id: 3 } })).toEqual({
      name: "delete-row",
      params: { id: 3 },
    });
  });

  it("rejects malformed requests", () => {
    for (const params of [
      null,
      [],
      {},
      { name: 3 },
      { name: "List" },
      { name: "../x" },
      { name: "a".repeat(65) },
      { name: "list", params: null },
      { name: "list", params: [] },
      { name: "list", params: "x" },
    ]) {
      expect(() => parseServerCallParams(params)).toThrow(
        expect.objectContaining({ code: "InvalidParams" }),
      );
    }
  });
});

describe("callExtensionServer", () => {
  it("posts to the extension's route and returns the handler result", async () => {
    authenticatedFetchMock.mockResolvedValue(
      new Response(JSON.stringify({ object: "extension_call", result: { ok: true } })),
    );

    await expect(
      callExtensionServer("acme.review", { name: "delete", params: { id: 9 } }, signal()),
    ).resolves.toEqual({ ok: true });
    const [url, init] = authenticatedFetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/v1/extensions/acme.review/calls/delete");
    expect(JSON.parse(String(init.body))).toEqual({ params: { id: 9 } });
  });

  it("passes handler refusals to the page with the server's message", async () => {
    authenticatedFetchMock.mockResolvedValueOnce(failure(403, "forbidden", "not your row"));
    await expect(callExtensionServer("acme.review", request, signal())).rejects.toMatchObject({
      code: "PermissionDenied",
      message: "not your row",
    });

    authenticatedFetchMock.mockResolvedValueOnce(
      failure(400, "invalid_input", "id must be a number"),
    );
    await expect(callExtensionServer("acme.review", request, signal())).rejects.toMatchObject({
      code: "InvalidParams",
    });

    authenticatedFetchMock.mockResolvedValueOnce(failure(429, "rate_limited", "Too many"));
    await expect(callExtensionServer("acme.review", request, signal())).rejects.toMatchObject({
      code: "RateLimited",
    });
  });

  it("hides the detail of internal failures from the page", async () => {
    authenticatedFetchMock.mockResolvedValue(failure(500, "internal_error", "warehouse password"));

    await expect(callExtensionServer("acme.review", request, signal())).rejects.toMatchObject({
      code: "HostError",
      message: "Server call failed",
    });
  });

  it("reports a failed request as a host error and rethrows cancellation", async () => {
    authenticatedFetchMock.mockRejectedValueOnce(new TypeError("network down"));
    await expect(callExtensionServer("acme.review", request, signal())).rejects.toMatchObject({
      code: "HostError",
    });

    const controller = new AbortController();
    controller.abort();
    const aborted = new DOMException("aborted", "AbortError");
    authenticatedFetchMock.mockRejectedValueOnce(aborted);
    await expect(callExtensionServer("acme.review", request, controller.signal)).rejects.toBe(
      aborted,
    );
  });
});
