import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { PlanComparison } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { roundedDeviceLocation } from './location';
import { clockTime, PlannerScreen } from './PlannerScreen';

jest.mock('../../api/generated', () => ({
  comparePlan: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));
jest.mock('./location', () => ({ roundedDeviceLocation: jest.fn() }));

type Reply = { data?: unknown; error?: unknown };
const comparePlan = api.comparePlan as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const location = jest.mocked(roundedDeviceLocation);
const en = MESSAGES['en-PK'];
const NOW = new Date('2026-11-28T12:10:00Z');

// Labelled fixture response (not real data), shaped like the API's PlanComparison.
const RESULT: PlanComparison = {
  certainty: 'limited',
  certainty_reasons: ['no_signed_profile', 'forecast_error_not_assessed'],
  data_as_of: '2026-11-28T12:00:00Z',
  source: {
    name: 'Fixture source',
    attribution: 'Fixture attribution',
    point_name: 'Lahore',
    distance_km: 1.2,
    model: 'fixture',
    kind: 'forecast',
  },
  options: [
    {
      kind: 'planned',
      start: '2026-11-28T12:10:00Z',
      duration_min: 60,
      activity: 'moderate',
      exposure_index: 696,
      no_index_reason: null,
      relative_to_planned: 100,
      no_relative_reason: null,
    },
    {
      kind: 'later',
      start: '2026-11-28T13:10:00Z',
      duration_min: 60,
      activity: 'moderate',
      exposure_index: 430.6,
      no_index_reason: null,
      relative_to_planned: 61.87,
      no_relative_reason: null,
    },
    {
      kind: 'lighter',
      start: '2026-11-28T12:10:00Z',
      duration_min: 60,
      activity: 'light',
      exposure_index: 312,
      no_index_reason: null,
      relative_to_planned: 44.8,
      no_relative_reason: null,
    },
    {
      kind: 'stay_in',
      start: null,
      duration_min: null,
      activity: null,
      exposure_index: null,
      no_index_reason: 'indoor_not_measured',
      relative_to_planned: null,
      no_relative_reason: 'option_has_no_index',
    },
  ],
  limitations: ['relative_comparison_not_a_dose', 'not_a_personal_measurement'],
  method_version: 'exposure-pm25-v1',
  planner_version: 'planner-options-v1',
};

async function open() {
  await renderScreen(
    <PlannerScreen onEmergency={jest.fn()} onSignOut={jest.fn()} now={() => NOW} />,
  );
}

describe('PlannerScreen', () => {
  beforeEach(() => {
    comparePlan.mockReset();
    location.mockReset();
  });

  it('compares a plan for a chosen city and shows every option without picking one', async () => {
    comparePlan.mockResolvedValue({ data: RESULT });
    await open();

    await fireEvent.press(screen.getByRole('button', { name: en['city.lahore'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['activity.light'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['planner.compare'] }));

    expect(await screen.findByText(en['certainty.limited'])).toBeTruthy();
    expect(comparePlan).toHaveBeenCalledWith({
      body: {
        start: '2026-11-28T12:10:00.000Z',
        duration_min: 60,
        activity: 'light',
        latitude: 31.52,
        longitude: 74.359,
      },
    });
    expect(screen.getByText(en['option.planned'])).toBeTruthy();
    expect(screen.getByText('Exposure index 62 (your plan = 100)')).toBeTruthy();
    expect(screen.getByText(en['option.stayIn'])).toBeTruthy();
    expect(screen.getByText(en['option.noIndex.indoor_not_measured'])).toBeTruthy();
    expect(screen.queryByText(en['reason.no_signed_profile'])).toBeNull(); // not shown any more
    expect(screen.getByText(en['limitation.relative_comparison_not_a_dose'])).toBeTruthy();
    expect(screen.getByText('Air data: Fixture attribution')).toBeTruthy();
    expect(screen.queryByText(/safe/i)).toBeNull();
  });

  it('cannot compare before a place is chosen', async () => {
    await open();

    await fireEvent.press(screen.getByRole('button', { name: en['planner.compare'] }));

    expect(comparePlan).not.toHaveBeenCalled();
  });

  it('uses the rounded device location when shared, and says so when it is not', async () => {
    location.mockResolvedValueOnce(null);
    await open();

    await fireEvent.press(screen.getByRole('button', { name: en['planner.useLocation'] }));
    expect(await screen.findByText(en['planner.locationDenied'])).toBeTruthy();

    location.mockResolvedValueOnce({ latitude: 30.158, longitude: 71.525 });
    comparePlan.mockResolvedValue({ data: RESULT });
    await fireEvent.press(screen.getByRole('button', { name: en['planner.useLocation'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['planner.compare'] }));

    await waitFor(() =>
      expect(comparePlan).toHaveBeenCalledWith({
        body: expect.objectContaining({ latitude: 30.158, longitude: 71.525 }),
      }),
    );
  });

  it('shows why no comparison is possible', async () => {
    comparePlan.mockResolvedValue({
      data: {
        ...RESULT,
        certainty: 'abstain',
        certainty_reasons: ['no_data_nearby'],
        options: [],
        source: null,
        data_as_of: null,
      },
    });
    await open();

    await fireEvent.press(screen.getByRole('button', { name: en['city.multan'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['planner.compare'] }));

    expect(await screen.findByText(en['certainty.abstain'])).toBeTruthy();
    expect(screen.getByText(en['reason.no_data_nearby'])).toBeTruthy();
  });

  it('says when the server cannot be reached', async () => {
    comparePlan.mockRejectedValue(new TypeError('Network request failed'));
    await open();

    await fireEvent.press(screen.getByRole('button', { name: en['city.lahore'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['planner.compare'] }));

    expect(await screen.findByText(en['error.network'])).toBeTruthy();
  });

  it('formats times for the chosen language', () => {
    expect(clockTime('2026-11-28T13:10:00Z', 'en-PK')).toMatch(/\d{1,2}:\d{2}/);
  });
});
