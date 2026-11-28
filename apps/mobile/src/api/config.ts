import Constants from 'expo-constants';

import { client } from './generated/client.gen';

// Development default: the Android emulator's address for the computer running the API.
// Builds set `extra.apiBaseUrl` in app.json (or app.config) to the deployed API.
export const DEFAULT_API_BASE_URL = 'http://10.0.2.2:8000';

export function apiBaseUrl(): string {
  const extra: unknown = Constants.expoConfig?.extra;
  if (typeof extra === 'object' && extra !== null && 'apiBaseUrl' in extra) {
    const url = (extra as { apiBaseUrl: unknown }).apiBaseUrl;
    if (typeof url === 'string' && url.length > 0) return url;
  }
  return DEFAULT_API_BASE_URL;
}

/** Point the generated client at the API and give it the session's bearer token. */
export function configureApi(accessToken: () => Promise<string | undefined>): void {
  client.setConfig({ baseUrl: apiBaseUrl(), auth: () => accessToken() });
}
