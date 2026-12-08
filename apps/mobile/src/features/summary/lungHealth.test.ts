import { describe, expect, it } from '@jest/globals';

import type {
  PeakFlowReading,
  RespiratoryProfile,
  SymptomHistory,
  XrayResult,
} from '../../api/generated';
import { LOCALES } from '../../i18n/messages';
import { lowestExposure, PERSONAL_KEYS, personalRisk, personalText } from '../planner/personal';
import { latestXrayResult, lungHealth, type LungHealthInput } from './lungHealth';
import { SUMMARY_KEYS, SUMMARY_TEXT } from './summaryText';

// Labelled fixtures, not a real person's data.
const NONE: LungHealthInput = {
  respiratory: null,
  lung: null,
  symptoms: null,
  peakFlow: [],
  xray: null,
};
const PROFILE: RespiratoryProfile = {
  conditions: [],
  inhalers: [],
  sensitive_group: false,
  smoke_exposure: [],
  smoking: 'never',
  symptoms: [],
  symptoms_reported_at: null,
  tb_test_advised: false,
  triggers: [],
  updated_at: '2026-12-02T09:00:00Z',
};
const checkIns = (score: number): SymptomHistory => ({
  entries: [
    {
      id: 'a',
      client_event_id: 'e',
      logged_at: '2026-12-02T08:00:00Z',
      wheeze: 0,
      cough: score,
      breathlessness: 0,
      chest_tightness: 0,
      night_waking: false,
      activity_limited: false,
      reliever_uses: 0,
      score,
    },
  ],
  trend: { direction: 'same', last_7_days_average: null, previous_7_days_average: null },
  asthma_control: null,
});
const reading = (pct: number): PeakFlowReading => ({
  id: 'p',
  client_event_id: 'p',
  measured_at: '2026-12-02T08:00:00Z',
  received_at: '2026-12-02T08:00:01Z',
  pef_l_min: 400,
  pct_personal_best: pct,
});
const xray = (decision: XrayResult['decision_state']): XrayResult => ({
  decision_state: decision,
  quality_reasons: [],
  calibrated_score: 0.9,
  zone_probabilities: null,
  involved_zone_count: null,
  model_version: 'fixture',
});

describe('lungHealth', () => {
  it('says "not enough information" with no data and asks for a profile', () => {
    const health = lungHealth(NONE);
    expect(health.level).toBe('unknown');
    expect(health.score).toBeNull();
    expect(health.needsProfile).toBe(true);
  });

  it('is good with a clean profile, few symptoms and a green peak flow', () => {
    const health = lungHealth({
      ...NONE,
      respiratory: PROFILE,
      symptoms: checkIns(0),
      peakFlow: [reading(95)],
    });
    expect(health.level).toBe('good');
    expect(health.score).toBe(100);
    expect(health.air).toBe('normal');
    expect(health.tb).toBe('none');
    expect(health.sources).toBe(3);
  });

  it('asks for a doctor on a red-zone peak flow and puts that reason first', () => {
    const health = lungHealth({ ...NONE, respiratory: PROFILE, peakFlow: [reading(40)] });
    expect(health.level).toBe('see_doctor');
    expect(health.factors[0]?.key).toBe('peakRed');
    expect(health.air).toBe('high');
  });

  it('flags TB for WHO screen symptoms and for a positive X-ray, without saying "you have TB"', () => {
    const symptoms = lungHealth({
      ...NONE,
      respiratory: { ...PROFILE, symptoms: ['cough_2_weeks_or_more', 'night_sweats'] },
    });
    expect(symptoms.tb).toBe('symptoms');
    expect(symptoms.level).toBe('see_doctor');

    const both = lungHealth({
      ...NONE,
      respiratory: { ...PROFILE, symptoms: ['fever'] },
      xray: xray('screen-positive-research'),
    });
    expect(both.tb).toBe('symptoms_and_xray');

    const negative = lungHealth({ ...NONE, xray: xray('screen-negative-research') });
    expect(negative.tb).toBe('none');
    expect(negative.factors.map((f) => f.key)).toContain('xrayNegative');
  });

  it('ignores a photo the quality gate rejected', () => {
    const health = lungHealth({ ...NONE, xray: xray('rejected-quality') });
    expect(health.sources).toBe(0);
    expect(health.level).toBe('unknown');
  });

  it('makes people with lung conditions or who smoke sensitive to air', () => {
    expect(lungHealth({ ...NONE, respiratory: { ...PROFILE, conditions: ['asthma'] } }).air).toBe(
      'sensitive',
    );
    expect(lungHealth({ ...NONE, respiratory: { ...PROFILE, smoking: 'current' } }).air).toBe(
      'sensitive',
    );
  });

  it('picks the newest upload that has a result', () => {
    expect(
      latestXrayResult([
        { received_at: '2026-12-01T00:00:00Z', result: xray('screen-negative-research') },
        { received_at: '2026-12-02T00:00:00Z', result: xray('abstain') },
        { received_at: '2026-12-03T00:00:00Z', result: null },
      ])?.decision_state,
    ).toBe('abstain');
  });
});

describe('personal air advice', () => {
  it('shifts the EPA level by the person sensitivity', () => {
    expect(personalRisk('good', 'normal')).toBe('low');
    expect(personalRisk('moderate', 'sensitive')).toBe('some');
    expect(personalRisk('unhealthy_for_sensitive_groups', 'high')).toBe('high');
    expect(personalRisk('very_unhealthy', 'high')).toBe('very_high');
    // Healthy lungs follow EPA's advice for everyone: unhealthy air is "some", not "high".
    expect(personalRisk('unhealthy_for_sensitive_groups', 'normal')).toBe('low');
    expect(personalRisk('unhealthy', 'normal')).toBe('some');
    expect(personalRisk('very_unhealthy', 'normal')).toBe('high');
    expect(personalRisk('hazardous', 'normal')).toBe('very_high');
    // The same air is a bigger risk for weaker lungs.
    expect(personalRisk('unhealthy', 'sensitive')).toBe('high');
    expect(personalRisk('unhealthy', 'high')).toBe('very_high');
  });

  it('marks only an option below the plan as the lowest exposure', () => {
    const option = (relative: number | null) =>
      ({ kind: 'later', relative_to_planned: relative }) as never;
    expect(lowestExposure([option(100), option(62), option(80)])).toBe(1);
    expect(lowestExposure([option(100), option(null)])).toBeNull();
  });
});

describe('summary and personal texts', () => {
  it.each(LOCALES)('%s has every key, never "safe", never "you have TB"', (locale) => {
    for (const key of SUMMARY_KEYS) {
      const text = SUMMARY_TEXT[locale][key];
      expect(text.trim().length).toBeGreaterThan(0);
      expect(text.toLowerCase()).not.toMatch(/\bsafe\b|you have tb/);
    }
    for (const key of PERSONAL_KEYS) {
      expect(personalText(locale, key).toLowerCase()).not.toMatch(/\bsafe\b/);
    }
  });
});
