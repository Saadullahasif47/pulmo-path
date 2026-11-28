import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { PeakFlowReading } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { PeakFlowScreen } from './PeakFlowScreen';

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
  client_event_id: 'e1',
  measured_at: '2026-11-28T09:00:00Z',
  received_at: '2026-11-28T09:00:01Z',
  pef_l_min: 400,
  pct_personal_best: 80,
};

async function open() {
  let n = 0;
  const newId = jest.fn(() => `event-${++n}`);
  await renderScreen(<PeakFlowScreen onEmergency={jest.fn()} now={() => NOW} newId={newId} />);
  return newId;
}

async function enter(value: string) {
  await fireEvent.changeText(screen.getByLabelText(en['peakFlow.reading']), value);
  await fireEvent.press(screen.getByRole('button', { name: en['peakFlow.save'] }));
}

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

  it('retries an unsent reading with the same event ID (S24)', async () => {
    addPeakFlow
      .mockRejectedValueOnce(new TypeError('Network request failed'))
      .mockResolvedValue({ data: { reading: READING, status: 'stored' } });
    const newId = await open();

    await enter('400');
    expect(await screen.findByText(en['error.network'])).toBeTruthy();
    await enter('400');

    await waitFor(() => expect(addPeakFlow).toHaveBeenCalledTimes(2));
    const ids = addPeakFlow.mock.calls.map(
      ([options]) => (options as { body: { client_event_id: string } }).body.client_event_id,
    );
    expect(ids).toEqual(['event-1', 'event-1']);
    expect(newId).toHaveBeenCalledTimes(1);
  });

  it.each(['49', '901', 'abc', ''])('refuses %s before sending', async (value) => {
    await open();

    await enter(value);

    expect(screen.getByText(en['peakFlow.invalid'])).toBeTruthy();
    expect(addPeakFlow).not.toHaveBeenCalled();
  });

  it('points to the phone clock when the server says the time is in the future', async () => {
    addPeakFlow.mockResolvedValue({ error: { code: 'measured_in_future' } });
    await open();

    await enter('400');

    expect(await screen.findByText(en['error.clock'])).toBeTruthy();
  });
});
