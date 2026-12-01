import type { KeyValueStore } from '../sync/outbox';
import { isSandboxBuild, setServerAddress } from './config';

/** Where a sandbox build keeps a server address typed in on the device. */
export const SERVER_ADDRESS_KEY = 'lungguard.serverAddress';
const DEFAULT_PORT = 8000;
// A host is an IPv4 address or a name made of letters, digits, dots and hyphens.
const HOST = /^(?:\d{1,3}(?:\.\d{1,3}){3}|[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9-]+)*)$/i;

/**
 * Turn what a person typed ("192.168.43.5", "192.168.43.5:8000", "http://laptop.local:8000")
 * into an API address, or null when it is not one. No path, query or credentials are accepted.
 */
export function normaliseServerAddress(input: string): string | null {
  const text = input.trim();
  const match = /^(?:(https?):\/\/)?([^/:?#@\s]+)(?::(\d{1,5}))?\/?$/i.exec(text);
  if (!match) return null;
  const [, scheme = 'http', host = '', portText] = match;
  if (!HOST.test(host)) return null;
  if (/^\d+(\.\d+){3}$/.test(host) && host.split('.').some((part) => Number(part) > 255)) {
    return null;
  }
  const port = portText === undefined ? DEFAULT_PORT : Number(portText);
  if (port < 1 || port > 65535) return null;
  return `${scheme.toLowerCase()}://${host.toLowerCase()}:${port}`;
}

export async function loadServerAddress(store: KeyValueStore): Promise<string | null> {
  const saved = await store.get(SERVER_ADDRESS_KEY);
  return saved === null ? null : normaliseServerAddress(saved);
}

export async function saveServerAddress(store: KeyValueStore, address: string): Promise<void> {
  await store.set(SERVER_ADDRESS_KEY, address);
}

/** At start-up, a sandbox build goes back to the server address saved on this device, if any. */
export async function restoreServerAddress(store: KeyValueStore): Promise<void> {
  if (!isSandboxBuild()) return;
  try {
    const saved = await loadServerAddress(store);
    if (saved !== null) setServerAddress(saved);
  } catch {
    // An unreadable keystore keeps the build's own address.
  }
}
