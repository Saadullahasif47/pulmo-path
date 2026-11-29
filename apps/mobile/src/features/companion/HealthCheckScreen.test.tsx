import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { SymptomHistory } from '../../api/generated';
import { LOCALES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { type KeyValueStore, Outbox } from '../../sync/outbox';
import { type CheckIn, dailyScores, HealthCheckScreen } from './HealthCheckScreen';
import { HEALTH_KEYS, HEALTH_TEXT } from './healthText';

jest.mock('expo-crypto', () => ({ randomUUID: jest.fn(() => 'unused') }));
jest.mock('../../api/generated', () => ({
  addSymptoms: jest.fn(),
  symptomHistory: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const addSymptoms = api.addSymptoms as unknown as jest.Mock<
  (o: { body: CheckIn }) => Promise<Reply>
>;
const symptomHistory = api.symptomHistory as unknown as jest.Mock<() => Promise<Reply>>;
const en = HEALTH_TEXT['en-PK'];
const NOW = new Date('2026-11-30T09:00:00Z');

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

// Labelled fixture history, not a real person's data.
const HISTORY: SymptomHistory = {
  entries: [
    {
      id: 'a',
      client_event_id: 'e1',
      logged_at: '2026-11-30T08:00:00Z',
      wheeze: 1,
      cough: 2,
      breathlessness: 0,
      chest_tightness: 0,
      night_waking: true,
      activity_limited: false,
      reliever_uses: 1,
      score: 3,
    },
  ],
  trend: { direction: 'worse', last_7_days_average: 3, previous_7_days_average: 1.5 },
  asthma_control: {
    control: 'partly_controlled',
    daytime_symptoms_more_than_twice_a_week: true,
    any_night_waking: true,
    reliever_more_than_twice_a_week: false,
    any_activity_limitation: false,
    days_logged: 20,
  },
};

describe('health check texts', () => {
  it.each(LOCALES)('%s has every key, each with text, never "safe"', (locale) => {
    for (const key of HEALTH_KEYS) {
      const text = HEALTH_TEXT[locale][key];
      expect(text.trim().length).toBeGreaterThan(0);
      expect(text.toLowerCase()).not.toMatch(/\bsafe\b/);
    }
  });
});

describe('dailyScores', () => {
  it('gives one bar per Pakistan day, the latest check-in of each day, empty days as null', () => {
    const history: SymptomHistory = {
      ...HISTORY,
      entries: [
        { ...HISTORY.entries[0]!, logged_at: '2026-11-30T08:00:00Z', score: 3 },
        { ...HISTORY.entries[0]!, logged_at: '2026-11-30T02:00:00Z', score: 9 },
        { ...HISTORY.entries[0]!, logged_at: '2026-11-28T08:00:00Z', score: 5 },
      ],
    };
    const scores = dailyScores(history, NOW);
    expect(scores).toHaveLength(14);
    expect(scores[13]).toBe(3); // the later check-in of 30 November
    expect(scores[11]).toBe(5);
    expect(scores[12]).toBeNull();
  });
});

describe('HealthCheckScreen', () => {
  beforeEach(() => {
    addSymptoms.mockReset();
    symptomHistory.mockReset();
  });

  it('sends the answers with a client event ID and shows the trend and asthma control', async () => {
    addSymptoms.mockResolvedValue({ data: { status: 'stored' } });
    symptomHistory.mockResolvedValue({ data: HISTORY });
    await renderScreen(
      <HealthCheckScreen
        onEmergency={jest.fn()}
        now={() => NOW}
        newId={() => 'event-1'}
        outbox={new Outbox<CheckIn>(memoryStore(), 'hc')}
      />,
    );
    await waitFor(() => expect(symptomHistory).toHaveBeenCalled());

    await fireEvent.press(screen.getAllByRole('button', { name: en['level.2'] })[1]!); // cough
    await fireEvent.press(screen.getAllByRole('button', { name: en.yes })[0]!); // night waking
    await fireEvent.press(screen.getByRole('button', { name: '+' }));
    await fireEvent.press(screen.getByRole('button', { name: en.save }));

    expect(addSymptoms.mock.calls[0]?.[0].body).toEqual({
      client_event_id: 'event-1',
      logged_at: NOW.toISOString(),
      wheeze: 0,
      cough: 2,
      breathlessness: 0,
      chest_tightness: 0,
      night_waking: true,
      activity_limited: false,
      reliever_uses: 1,
    });
    expect(await screen.findByText(en.saved)).toBeTruthy();
    expect(screen.getByText(en['trend.worse'])).toBeTruthy();
    expect(screen.getByText(en['asthma.partly_controlled'])).toBeTruthy();
    expect(screen.getByText(en['asthma.review'])).toBeTruthy();
    expect(screen.getAllByTestId('bar')).toHaveLength(1);
  });

  it('keeps a check-in on the phone when offline', async () => {
    addSymptoms.mockResolvedValue({ error: { code: 'network' } });
    symptomHistory.mockResolvedValue({ error: { code: 'network' } });
    await renderScreen(
      <HealthCheckScreen
        onEmergency={jest.fn()}
        now={() => NOW}
        newId={() => 'event-2'}
        outbox={new Outbox<CheckIn>(memoryStore(), 'hc')}
      />,
    );
    await fireEvent.press(screen.getByRole('button', { name: en.save }));
    expect(await screen.findByText(en.savedOffline)).toBeTruthy();
    expect(screen.queryByTestId('asthma-control')).toBeNull();
  });
});
