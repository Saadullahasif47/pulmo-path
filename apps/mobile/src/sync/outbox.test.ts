import { describe, expect, it, jest } from '@jest/globals';

import { type KeyValueStore, Outbox, type SendResult } from './outbox';

type Entry = { client_event_id: string; value: number };

function memory(): KeyValueStore & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    get: async (key) => data.get(key) ?? null,
    set: async (key, value) => {
      data.set(key, value);
    },
    remove: async (key) => {
      data.delete(key);
    },
  };
}

const entry = (id: string, value = 400): Entry => ({ client_event_id: id, value });

describe('Outbox (S24)', () => {
  it('keeps entries across app restarts and sends them oldest first', async () => {
    const store = memory();
    await new Outbox<Entry>(store, 'pf').add(entry('a'));
    await new Outbox<Entry>(store, 'pf').add(entry('b'));
    const sent: string[] = [];

    const report = await new Outbox<Entry>(store, 'pf').flush(async (item) => {
      sent.push(item.client_event_id);
      return 'sent';
    });

    expect(sent).toEqual(['a', 'b']);
    expect(report).toEqual({ sent: 2, rejected: 0, waiting: 0 });
    expect([...store.data.keys()]).toEqual(['lungguard.outbox.pf.index']);
  });

  it('stops at a lost connection and keeps the rest in order', async () => {
    const outbox = new Outbox<Entry>(memory(), 'pf');
    for (const id of ['a', 'b', 'c']) await outbox.add(entry(id));
    const results: SendResult[] = ['sent', 'retry_later'];

    const report = await outbox.flush(async () => results.shift() ?? 'sent');

    expect(report).toEqual({ sent: 1, rejected: 0, waiting: 2 });
    expect((await outbox.waiting()).map((e) => e.client_event_id)).toEqual(['b', 'c']);
  });

  it('removes and counts an entry the server refuses, instead of retrying it forever', async () => {
    const outbox = new Outbox<Entry>(memory(), 'pf');
    await outbox.add(entry('bad'));
    await outbox.add(entry('good'));

    const report = await outbox.flush(async (item) =>
      item.client_event_id === 'bad' ? 'rejected' : 'sent',
    );

    expect(report).toEqual({ sent: 1, rejected: 1, waiting: 0 });
  });

  it('adds the same event once and refuses more than the cap', async () => {
    const outbox = new Outbox<Entry>(memory(), 'pf', 2);

    expect(await outbox.add(entry('a'))).toBe('queued');
    expect(await outbox.add(entry('a'))).toBe('queued');
    expect(await outbox.add(entry('b'))).toBe('queued');
    expect(await outbox.add(entry('c'))).toBe('full');
    expect((await outbox.waiting()).map((e) => e.client_event_id)).toEqual(['a', 'b']);
  });

  it('runs one flush at a time, so nothing is sent twice', async () => {
    const outbox = new Outbox<Entry>(memory(), 'pf');
    await outbox.add(entry('a'));
    const send = jest.fn(async () => 'sent' as const);

    await Promise.all([outbox.flush(send), outbox.flush(send)]);

    expect(send).toHaveBeenCalledTimes(1);
  });

  it('ignores a damaged index', async () => {
    const store = memory();
    store.data.set('lungguard.outbox.pf.index', '{"not": "a list"}');

    expect(await new Outbox<Entry>(store, 'pf').waiting()).toEqual([]);
  });
});
