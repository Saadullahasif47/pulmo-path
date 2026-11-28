import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { PeakFlowReading } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { type KeyValueStore, Outbox } from '../../sync/outbox';
import { type PeakFlowEntry, PeakFlowScreen } from './PeakFlowScreen';

jest.mock('expo-crypto', () => ({ randomUUID: jest.fn(() => 'unused') }));
jest.mock('../../api/generated', () => ({
  peakFlow: jest.fn(),
  addPeakFlow: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const peakFlow = api.peakFlow as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const addPeakFlow = api.addPeakFlow as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const en = MESSAGES['en-PK'];
const NOW = new Date('2026-11-28T09:00:00Z');

// Labelled fixture reading, not a real measurement.
const READING: PeakFlowReading = {
  id: 'r1',
  client_event_id: 'event-1',
  measured_at: '2026-11-28T09:00:00Z',
  received_at: '2026-11-28T09:00:01Z',
  pef_l_min: 400,
  pct_personal_best: 80,
};

function memoryStore(): KeyValueStore {
  const data = new Map<string, string>();
  return {
    get: async (key) => data.get(key) ?? null,
    set: async (key, value) => {
      data.set(key, value);
    },
    remove: async (key) => {
      data.delete(key);
    },
  };
}

async function open(outbox: Outbox<PeakFlowEntry> = new Outbox(memoryStore(), 'pf')) {
  let n = 0;
  const newId = jest.fn(() => `event-${++n}`);
  const view = await renderScreen(
    <PeakFlowScreen onEmergency={jest.fn()} now={() => NOW} newId={newId} outbox={outbox} />,
  );
  return { newId, outbox, view };
}

async function enter(value: string) {
  await fireEvent.changeText(screen.getByLabelText(en['peakFlow.reading']), value);
  await fireEvent.press(screen.getByRole('button', { name: en['peakFlow.save'] }));
}

const sentIds = () =>
  addPeakFlow.mock.calls.map(
    ([options]) => (options as { body: { client_event_id: string } }).body.client_event_id,
  );

describe('PeakFlowScreen', () => {
  beforeEach(() => {
    peakFlow.mockReset();
    addPeakFlow.mockReset();
    peakFlow.mockResolvedValue({ data: [] });
  });

  it('saves a reading with its own event ID and shows it with % of personal best', async () => {
    addPeakFlow.mockResolvedValue({ data: { reading: READING, status: 'stored' } });
    await open();
    peakFlow.mockResolvedValue({ data: [READING] });

    await enter('400');

    expect(await screen.findByText(en['peakFlow.saved'])).toBeTruthy();
    expect(addPeakFlow).toHaveBeenCalledWith({
      body: { client_event_id: 'event-1', measured_at: NOW.toISOString(), pef_l_min: 400 },
    });
    expect(await screen.findByText('80% of your personal best')).toBeTruthy();
    expect(screen.getByText(en['peakFlow.noZones'])).toBeTruthy();
  });

  it('keeps an offline reading on the phone and sends it later with the same ID (S24)', async () => {
    addPeakFlow.mockRejectedValue(new TypeError('Network request failed'));
    const { outbox, view } = await open();

    await enter('400');

    expect(await screen.findByText(en['peakFlow.savedOffline'])).toBeTruthy();
    expect(screen.getByText('Readings waiting to be sent: 1')).toBeTruthy();
    await view.unmount();

    // The app is opened again with a connection: the waiting reading goes first, once.
    addPeakFlow.mockReset();
    addPeakFlow.mockResolvedValue({ data: { reading: READING, status: 'stored' } });
    await open(outbox);

    await waitFor(() => expect(addPeakFlow).toHaveBeenCalledTimes(1));
    expect(sentIds()).toEqual(['event-1']);
    expect(await outbox.waiting()).toEqual([]);
  });

  it('tells the person when the server refuses a waiting reading, and removes it', async () => {
    addPeakFlow.mockResolvedValue({ error: { code: 'measured_in_future' } });
    const { outbox } = await open();

    await enter('400');

    expect(await screen.findByText(en['error.clock'])).toBeTruthy();
    expect(await outbox.waiting()).toEqual([]);
  });

  it('says when too many readings are already waiting', async () => {
    addPeakFlow.mockRejectedValue(new TypeError('Network request failed'));
    await open(new Outbox(memoryStore(), 'pf', 1));

    await enter('400');
    await screen.findByText(en['peakFlow.savedOffline']);
    await enter('410');

    expect(await screen.findByText(en['peakFlow.outboxFull'])).toBeTruthy();
  });

  it.each(['49', '901', 'abc', ''])('refuses %s before keeping anything', async (value) => {
    const { outbox } = await open();

    await enter(value);

    expect(screen.getByText(en['peakFlow.invalid'])).toBeTruthy();
    expect(addPeakFlow).not.toHaveBeenCalled();
    expect(await outbox.waiting()).toEqual([]);
  });
});
