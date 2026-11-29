import { describe, expect, it } from '@jest/globals';
import { screen } from '@testing-library/react-native';

import type { GuidanceOut } from '../../api/generated';
import { LOCALES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { GUIDANCE_KEYS, GUIDANCE_TEXT, guidanceText } from './guidance';
import { GuidanceCard } from './PlannerScreen';

// Labelled fixture, shaped like the API's GuidanceOut for "very unhealthy" air.
const VERY_UNHEALTHY: GuidanceOut = {
  aqi_category: 'very_unhealthy',
  pm25_ug_m3: 140,
  basis: 'highest_hourly_forecast_during_activity',
  sensitive_groups: [
    'avoid_all_outdoor_activity',
    'reschedule_or_indoors',
    'asthma_action_plan',
    'heart_symptoms_contact_provider',
  ],
  everyone_else: ['avoid_long_intense', 'consider_reschedule_indoors'],
  tips: ['away_from_busy_roads', 'indoor_particles', 'mask_respirator_only', 'heat_caution'],
  guidance_version: 'published-guidance-v1',
  sources: ['epa-452-f-23-002', 'epa-pm25-aqi-2024', 'who-personal-interventions-2024'],
};

describe('published guidance texts', () => {
  it.each(LOCALES)('%s has every key, each with text', (locale) => {
    for (const key of GUIDANCE_KEYS) {
      expect(GUIDANCE_TEXT[locale][key].trim().length).toBeGreaterThan(0);
    }
  });

  it('never calls anything "safe" and always names its sources', () => {
    for (const locale of LOCALES) {
      for (const text of Object.values(GUIDANCE_TEXT[locale])) {
        expect(text.toLowerCase()).not.toMatch(/\bsafe\b/);
      }
      expect(GUIDANCE_TEXT[locale].source).toMatch(/EPA/);
    }
  });

  it('fills values and ignores codes it does not know', () => {
    expect(guidanceText('en-PK', 'level', { category: 'Unhealthy', value: 60 })).toBe(
      'Air during your plan: Unhealthy (PM2.5 up to 60 µg/m³)',
    );
    expect(guidanceText('en-PK', 'action.unknown_future_code')).toBeNull();
  });
});

describe('GuidanceCard', () => {
  it('shows the level, both groups, the tips and the sources', async () => {
    await renderScreen(<GuidanceCard guidance={VERY_UNHEALTHY} locale="en-PK" />);

    expect(
      screen.getByText('Air during your plan: Very unhealthy (PM2.5 up to 140 µg/m³)'),
    ).toBeTruthy();
    expect(screen.getByText('If you have a lung or heart condition')).toBeTruthy();
    expect(screen.getByText('• Avoid all physical activity outdoors.')).toBeTruthy();
    expect(screen.getByText('• Avoid long or intense outdoor activities.')).toBeTruthy();
    expect(screen.getByText(/certified, tight-fitting N95/)).toBeTruthy();
    expect(screen.getByText(/US EPA Air Quality Guide/)).toBeTruthy();
  });

  it('says when the guide lists nothing for everyone else', async () => {
    await renderScreen(
      <GuidanceCard
        guidance={{
          ...VERY_UNHEALTHY,
          aqi_category: 'unhealthy_for_sensitive_groups',
          everyone_else: [],
        }}
        locale="ur-Latn-PK"
      />,
    );
    expect(
      screen.getByText('Is darje par baqi logon ke liye koi khaas qadam zaroori nahin.'),
    ).toBeTruthy();
  });
});
