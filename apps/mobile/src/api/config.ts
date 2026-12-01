import Constants from 'expo-constants';

import { client } from './generated/client.gen';

// Development default: the Android emulator's address for the computer running the API.
// Builds set `extra.apiBaseUrl` in app.json (or app.config) to the deployed API.
export const DEFAULT_API_BASE_URL = 'http://10.0.2.2:8000';

function extra(): Record<string, unknown> {
  const value: unknown = Constants.expoConfig?.extra;
  return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : {};
}

// A server address typed in on the device; honoured only in a sandbox build (see below).
let serverOverride: string | null = null;

export function apiBaseUrl(): string {
  if (serverOverride !== null && isSandboxBuild()) return serverOverride;
  const url = extra().apiBaseUrl;
  return typeof url === 'string' && url.length > 0 ? url : DEFAULT_API_BASE_URL;
}

/**
 * A sandbox build (``extra.sandbox: true``) is the only kind that may show the Research Lab
 * (S58). Store builds keep it false; the server must also allow it (GET /features).
 */
export function isSandboxBuild(): boolean {
  return extra().sandbox === true;
}

/**
 * Sandbox (demo) builds only: send every request to another server, such as a laptop on a phone
 * hotspot whose address is known only at the venue. Ordinary builds ignore it and keep app.json's.
 */
export function setServerAddress(address: string): boolean {
  if (!isSandboxBuild()) return false;
  serverOverride = address;
  client.setConfig({ baseUrl: address });
  return true;
}

/** Point the generated client at the API and give it the session's bearer token. */
export function configureApi(accessToken: () => Promise<string | undefined>): void {
  client.setConfig({ baseUrl: apiBaseUrl(), auth: () => accessToken() });
}
