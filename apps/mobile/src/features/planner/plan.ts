// Building a Smog Planner request on the phone (POST /api/v1/planner/compare).

import type { MessageKey } from '../../i18n/messages';

export type Activity = 'rest' | 'light' | 'moderate' | 'vigorous';
export const ACTIVITIES: readonly Activity[] = ['rest', 'light', 'moderate', 'vigorous'];
export const START_IN_HOURS = [0, 1, 2, 3, 6] as const;
export const DURATIONS_MIN = [15, 30, 60, 90] as const;

export type Point = { latitude: number; longitude: number };

// The plan's launch cities (services/api/app/integrations/regions.py), public city centres.
export const CITIES: { key: MessageKey; point: Point }[] = [
  { key: 'city.lahore', point: { latitude: 31.5204, longitude: 74.3587 } },
  { key: 'city.faisalabad', point: { latitude: 31.4504, longitude: 73.135 } },
  { key: 'city.multan', point: { latitude: 30.1575, longitude: 71.5249 } },
  { key: 'city.bahawalpur', point: { latitude: 29.3956, longitude: 71.6836 } },
];

/** About 100 m: the phone rounds before sending, the API rounds again (DF-06, Section 11). */
export function roundPoint({ latitude, longitude }: Point): Point {
  const round = (value: number) => Math.round(value * 1000) / 1000;
  return { latitude: round(latitude), longitude: round(longitude) };
}

export function planRequest(
  now: Date,
  startInHours: number,
  durationMin: number,
  activity: Activity,
  point: Point,
) {
  const rounded = roundPoint(point);
  return {
    start: new Date(now.getTime() + startInHours * 3_600_000).toISOString(),
    duration_min: durationMin,
    activity,
    latitude: rounded.latitude,
    longitude: rounded.longitude,
  };
}
