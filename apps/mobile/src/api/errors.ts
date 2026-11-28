// The API's single error envelope is { code, message, request_id } (services/api/app/core/errors.py).
// The phone shows its own translated text per code, never the server's English message.

export const NETWORK_ERROR = 'network';

export function errorCode(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'code' in error) {
    const code = (error as { code: unknown }).code;
    if (typeof code === 'string' && code.length > 0) return code;
  }
  return 'unknown';
}

export type ApiResult<T> = { ok: true; data: T } | { ok: false; code: string };

/** Run a generated-client call; a thrown fetch (no connection) becomes the "network" code. */
export async function call<T>(
  request: () => Promise<{ data?: T; error?: unknown }>,
): Promise<ApiResult<T>> {
  try {
    const { data, error } = await request();
    if (error !== undefined || data === undefined) return { ok: false, code: errorCode(error) };
    return { ok: true, data };
  } catch {
    return { ok: false, code: NETWORK_ERROR };
  }
}
