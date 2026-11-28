import { describe, expect, it } from '@jest/globals';

import { planRequest, roundPoint } from './plan';

describe('planner request', () => {
  it('rounds the location to 3 decimals (about 100 m) on the phone', () => {
    expect(roundPoint({ latitude: 31.520449, longitude: 74.358749 })).toEqual({
      latitude: 31.52,
      longitude: 74.359,
    });
  });

  it('sends a start with a time zone, the duration, the activity and the rounded point', () => {
    const now = new Date('2026-11-28T12:10:00Z');

    expect(planRequest(now, 2, 60, 'light', { latitude: 31.52049, longitude: 74.35875 })).toEqual({
      start: '2026-11-28T14:10:00.000Z',
      duration_min: 60,
      activity: 'light',
      latitude: 31.52,
      longitude: 74.359,
    });
  });
});
