// Device session (ADR-003): the refresh token lives only in the platform keystore (SecureStore),
// the short-lived access token only in memory. Refresh tokens rotate on every use, and reusing
// an old one ends the session on the server, so only one refresh runs at a time.

import type { ApiResult } from '../../api/errors';

export type TokenPair = {
  access_token: string;
  expires_in: number;
  refresh_token: string;
  session_id: string;
};

export interface TokenStore {
  read(): Promise<string | null>;
  write(refreshToken: string): Promise<void>;
  remove(): Promise<void>;
}

export type Refresher = (refreshToken: string) => Promise<ApiResult<TokenPair>>;

// Refresh a little before expiry so a request never leaves with a token about to lapse.
const EARLY_REFRESH_MS = 30_000;

export class Session {
  private access: { token: string; expiresAt: number } | null = null;
  private refreshing: Promise<boolean> | null = null;

  constructor(
    private readonly store: TokenStore,
    private readonly refresher: Refresher,
    private readonly now: () => number = Date.now,
  ) {}

  /** Start-up: true when a stored session could be renewed. */
  async restore(): Promise<boolean> {
    return this.renew();
  }

  async accept(tokens: TokenPair): Promise<void> {
    await this.store.write(tokens.refresh_token);
    this.access = {
      token: tokens.access_token,
      expiresAt: this.now() + tokens.expires_in * 1000,
    };
  }

  /** A valid access token, renewed when needed; undefined when signed out or offline. */
  async accessToken(): Promise<string | undefined> {
    if (this.access && this.now() < this.access.expiresAt - EARLY_REFRESH_MS) {
      return this.access.token;
    }
    return (await this.renew()) ? this.access?.token : undefined;
  }

  async clear(): Promise<void> {
    this.access = null;
    await this.store.remove();
  }

  private renew(): Promise<boolean> {
    this.refreshing ??= this.doRenew().finally(() => {
      this.refreshing = null;
    });
    return this.refreshing;
  }

  private async doRenew(): Promise<boolean> {
    const stored = await this.store.read();
    if (stored === null) return false;
    const result = await this.refresher(stored);
    if (result.ok) {
      await this.accept(result.data);
      return true;
    }
    if (result.code !== 'network') await this.clear(); // rejected: the session is over
    return false;
  }
}
