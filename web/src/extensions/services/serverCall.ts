import { apiErrorFromResponse } from "@/lib/apiError";
import { authenticatedFetch } from "@/lib/identity";
import { ExtensionHostServiceError } from "./errors";

const CALL_NAME_PATTERN = /^[a-z][a-z0-9_-]{0,63}$/;

// Server codes a page can act on; anything else surfaces as an opaque HostError.
const PAGE_VISIBLE_ERROR_CODES: Record<string, string> = {
  invalid_input: "InvalidParams",
  forbidden: "PermissionDenied",
  not_found: "NotFound",
  rate_limited: "RateLimited",
  unauthorized: "Unavailable",
};

export interface ServerCallRequest {
  name: string;
  params: Record<string, unknown>;
}

export function parseServerCallParams(params: unknown): ServerCallRequest {
  if (!params || typeof params !== "object" || Array.isArray(params)) {
    throw new ExtensionHostServiceError("InvalidParams", "Expected an object");
  }
  const { name, params: callParams } = params as Record<string, unknown>;
  if (typeof name !== "string" || !CALL_NAME_PATTERN.test(name)) {
    throw new ExtensionHostServiceError("InvalidParams", "name is invalid");
  }
  if (
    callParams !== undefined &&
    (callParams === null || typeof callParams !== "object" || Array.isArray(callParams))
  ) {
    throw new ExtensionHostServiceError("InvalidParams", "params must be an object");
  }
  return { name, params: (callParams ?? {}) as Record<string, unknown> };
}

/** Call the extension's own server handler; the server derives the caller from the session. */
export async function callExtensionServer(
  extensionId: string,
  request: ServerCallRequest,
  signal: AbortSignal,
): Promise<unknown> {
  let response: Response;
  try {
    response = await authenticatedFetch(
      `/v1/extensions/${encodeURIComponent(extensionId)}/calls/${request.name}`,
      {
        method: "POST",
        // The page sees RateLimited and decides whether to retry its own call.
        retryRateLimited: false,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ params: request.params }),
        signal,
      },
    );
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ExtensionHostServiceError("HostError", "Server call request failed");
  }
  if (!response.ok) {
    const error = await apiErrorFromResponse(response);
    const code = error.code ? PAGE_VISIBLE_ERROR_CODES[error.code] : undefined;
    if (!code) throw new ExtensionHostServiceError("HostError", "Server call failed");
    throw new ExtensionHostServiceError(code, error.message);
  }
  const body = (await response.json()) as { result?: unknown };
  return body.result ?? null;
}
