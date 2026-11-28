import { describe, expect, it, jest } from '@jest/globals';

import type { ApiResult } from '../../api/errors';
import { memoryStore } from '../../testing/render';
import { Session, type TokenPair } from './session';

const pair = (n: number, expiresIn = 600): TokenPair => ({
  access_token: `access-${n}`,
  expires_in: expiresIn,
  refresh_token: `refresh-${n}-must-be-long-enough`,
  session_id: '00000000-0000-0000-0000-000000000001',
});

function setup(stored: string | null, results: ApiResult<TokenPair>[]) {
  let now = 1_000_000;
  const store = memoryStore(stored);
  const refresher = jest.fn(
    async (_token: string) => results.shift() ?? { ok: false as const, code: 'x' },
  );
  const session = new Session(store, refresher, () => now);
  return { store, refresher, session, advance: (ms: number) => (now += ms) };
}

describe('Session', () => {
  it('keeps the refresh token in the secure store and the access token in memory', async () => {
    const { store, session } = setup(null, []);

    await session.accept(pair(1));

    expect(store.value).toBe(pair(1).refresh_token);
    expect(await session.accessToken()).toBe('access-1');
  });

  it('restores a stored session by rotating the refresh token', async () => {
    const { store, refresher, session } = setup('old-refresh', [{ ok: true, data: pair(2) }]);

    expect(await session.restore()).toBe(true);

    expect(refresher).toHaveBeenCalledWith('old-refresh');
    expect(store.value).toBe(pair(2).refresh_token);
  });

  it('renews shortly before expiry, once, even when requests overlap', async () => {
    const { refresher, session, advance } = setup(null, [{ ok: true, data: pair(2) }]);
    await session.accept(pair(1, 60));
    advance(31_000); // within 30 s of expiry

    const [a, b] = await Promise.all([session.accessToken(), session.accessToken()]);

    expect([a, b]).toEqual(['access-2', 'access-2']);
    expect(refresher).toHaveBeenCalledTimes(1);
  });

  it('forgets a session the server rejects', async () => {
    const { store, session } = setup('stolen', [{ ok: false, code: 'session_inactive' }]);

    expect(await session.restore()).toBe(false);
    expect(store.value).toBeNull();
  });

  it('keeps the session when only the network is down', async () => {
    const { store, session } = setup('kept', [{ ok: false, code: 'network' }]);

    expect(await session.restore()).toBe(false);
    expect(store.value).toBe('kept');
  });

  it('has nothing to restore without a stored token', async () => {
    const { refresher, session } = setup(null, []);

    expect(await session.restore()).toBe(false);
    expect(await session.accessToken()).toBeUndefined();
    expect(refresher).not.toHaveBeenCalled();
  });

  it('clears everything on sign-out', async () => {
    const { store, session } = setup(null, []);
    await session.accept(pair(1));

    await session.clear();

    expect(store.value).toBeNull();
    expect(await session.accessToken()).toBeUndefined();
  });
});
