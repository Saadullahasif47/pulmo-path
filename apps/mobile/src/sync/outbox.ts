// Durable outbox for health entries made offline (Master Plan Section 9 `src/sync`; S24).
//
// Every entry is written to the platform keystore before it is sent (encrypted at rest by the OS),
// one key per entry plus an index of IDs, so nothing is lost when the app closes or the phone has
// no signal. Entries are sent oldest first and keep their client event ID, so a retry is stored
// once on the server. The index is capped: the keystore is meant for small values.

export interface KeyValueStore {
  get(key: string): Promise<string | null>;
  set(key: string, value: string): Promise<void>;
  remove(key: string): Promise<void>;
}

export type SendResult = 'sent' | 'retry_later' | 'rejected';
export type FlushReport = { sent: number; rejected: number; waiting: number };

export const MAX_WAITING = 50;

export class Outbox<T extends { client_event_id: string }> {
  private flushing: Promise<FlushReport> | null = null;

  constructor(
    private readonly store: KeyValueStore,
    private readonly name: string,
    private readonly max: number = MAX_WAITING,
  ) {}

  private indexKey(): string {
    return `lungguard.outbox.${this.name}.index`;
  }

  private itemKey(id: string): string {
    return `lungguard.outbox.${this.name}.${id}`;
  }

  private async ids(): Promise<string[]> {
    const raw = await this.store.get(this.indexKey());
    if (raw === null) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((id): id is string => typeof id === 'string') : [];
  }

  private async writeIds(ids: string[]): Promise<void> {
    await this.store.set(this.indexKey(), JSON.stringify(ids));
  }

  /** Keep an entry; 'full' when too many are already waiting (nothing is written then). */
  async add(item: T): Promise<'queued' | 'full'> {
    const ids = await this.ids();
    if (ids.includes(item.client_event_id)) return 'queued';
    if (ids.length >= this.max) return 'full';
    await this.store.set(this.itemKey(item.client_event_id), JSON.stringify(item));
    await this.writeIds([...ids, item.client_event_id]); // the entry is written before the index
    return 'queued';
  }

  async waiting(): Promise<T[]> {
    const items: T[] = [];
    for (const id of await this.ids()) {
      const raw = await this.store.get(this.itemKey(id));
      if (raw !== null) items.push(JSON.parse(raw) as T);
    }
    return items;
  }

  private async remove(id: string): Promise<void> {
    await this.writeIds((await this.ids()).filter((other) => other !== id));
    await this.store.remove(this.itemKey(id));
  }

  /**
   * Send waiting entries oldest first. Stops at the first 'retry_later' (no connection), so the
   * order is kept; a 'rejected' entry is removed and counted, never retried forever.
   */
  flush(send: (item: T) => Promise<SendResult>): Promise<FlushReport> {
    this.flushing ??= this.doFlush(send).finally(() => {
      this.flushing = null;
    });
    return this.flushing;
  }

  private async doFlush(send: (item: T) => Promise<SendResult>): Promise<FlushReport> {
    let sent = 0;
    let rejected = 0;
    for (const item of await this.waiting()) {
      const result = await send(item);
      if (result === 'retry_later') break;
      await this.remove(item.client_event_id);
      if (result === 'sent') sent += 1;
      else rejected += 1;
    }
    return { sent, rejected, waiting: (await this.ids()).length };
  }
}
