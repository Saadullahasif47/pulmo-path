import { describe, expect, it, jest } from '@jest/globals';

import type { KeyValueStore } from '../sync/outbox';
import {
  loadServerAddress,
  normaliseServerAddress,
  restoreServerAddress,
  SERVER_ADDRESS_KEY,
  saveServerAddress,
} from './serverAddress';

const mockSetServerAddress = jest.fn((_address: string) => true);
let mockSandbox = true;
jest.mock('./config', () => ({
  isSandboxBuild: () => mockSandbox,
  setServerAddress: (address: string) => mockSetServerAddress(address),
}));

function mapStore(initial: Record<string, string> = {}): KeyValueStore & {
  data: Record<string, string>;
} {
  const data = { ...initial };
  return {
    data,
    get: async (key) => data[key] ?? null,
    set: async (key, value) => {
      data[key] = value;
    },
    remove: async (key) => {
      delete data[key];
    },
  };
}

describe('normaliseServerAddress', () => {
  it.each([
    ['192.168.43.20', 'http://192.168.43.20:8000'],
    [' 192.168.43.20:9000 ', 'http://192.168.43.20:9000'],
    ['http://192.168.43.20:8000/', 'http://192.168.43.20:8000'],
    ['HTTPS://Demo.Example.org', 'https://demo.example.org:8000'],
    ['laptop.local:8000', 'http://laptop.local:8000'],
  ])('accepts %s', (input, expected) => {
    expect(normaliseServerAddress(input)).toBe(expected);
  });

  it.each([
    '',
    'not an address',
    '192.168.43.300',
    '192.168.43.20:0',
    '192.168.43.20:70000',
    'ftp://192.168.43.20',
    'http://192.168.43.20:8000/v1',
    'http://user@192.168.43.20',
    '192.168.43.20?x=1',
  ])('refuses %j', (input) => {
    expect(normaliseServerAddress(input)).toBeNull();
  });
});

describe('saved server address', () => {
  it('saves, loads and ignores a damaged value', async () => {
    const store = mapStore();
    await saveServerAddress(store, 'http://192.168.43.20:8000');
    expect(store.data[SERVER_ADDRESS_KEY]).toBe('http://192.168.43.20:8000');
    expect(await loadServerAddress(store)).toBe('http://192.168.43.20:8000');
    expect(await loadServerAddress(mapStore({ [SERVER_ADDRESS_KEY]: 'junk value' }))).toBeNull();
  });

  it('is applied at start-up only in a sandbox build', async () => {
    const store = mapStore({ [SERVER_ADDRESS_KEY]: 'http://192.168.43.20:8000' });
    mockSandbox = false;
    await restoreServerAddress(store);
    expect(mockSetServerAddress).not.toHaveBeenCalled();

    mockSandbox = true;
    await restoreServerAddress(store);
    expect(mockSetServerAddress).toHaveBeenCalledWith('http://192.168.43.20:8000');
  });

  it('keeps the build address when the keystore cannot be read', async () => {
    mockSetServerAddress.mockClear();
    const broken: KeyValueStore = {
      get: async () => {
        throw new Error('locked');
      },
      set: async () => undefined,
      remove: async () => undefined,
    };
    await expect(restoreServerAddress(broken)).resolves.toBeUndefined();
    expect(mockSetServerAddress).not.toHaveBeenCalled();
  });
});
