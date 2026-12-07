// The Lung Health Summary: one transparent status built from everything the person has told the
// app (profile, daily check-ins, peak flow) and the latest Lung Check result. Rule-based, never a
// diagnosis: every point comes from a stated rule below, so the person can see why.
//
// Sources of the rules (in our own words):
// - Peak flow zones: 80% of personal best or more is the usual "green zone", 50-79% "yellow",
//   below 50% "red" (asthma action plans, e.g. NHLBI EPR-3).
// - TB symptom screen: cough for 2 weeks or more, coughing blood, fever, night sweats or weight
//   loss means "get tested for TB" (WHO consolidated guidelines on TB screening, 2021).
// - Sensitive groups for air pollution: people with lung or heart disease, and smokers (US EPA
//   AQI guidance), plus anyone whose lungs are not well today.

import type {
  LungProfile,
  PeakFlowReading,
  RespiratoryProfile,
  SymptomHistory,
  XrayResult,
} from '../../api/generated';

export type HealthLevel = 'good' | 'fair' | 'watch' | 'see_doctor' | 'unknown';
export type AirSensitivity = 'normal' | 'sensitive' | 'high';
export type TbConcern = 'none' | 'symptoms' | 'xray' | 'symptoms_and_xray' | 'on_treatment';
export type Tone = 'success' | 'info' | 'warning' | 'danger';

/** One reason the summary gives, in the order of importance. */
export type Factor = { key: FactorKey; tone: Tone; value?: number };

export type FactorKey =
  | 'coughingBlood'
  | 'tbSymptoms'
  | 'xrayPositive'
  | 'xrayNegative'
  | 'xrayUnclear'
  | 'tbTreatment'
  | 'peakRed'
  | 'peakYellow'
  | 'peakGreen'
  | 'symptomsHeavy'
  | 'symptomsSome'
  | 'symptomsLight'
  | 'trendWorse'
  | 'trendBetter'
  | 'asthmaUncontrolled'
  | 'asthmaPartly'
  | 'asthmaControlled'
  | 'chronicCondition'
  | 'currentSmoker'
  | 'smokeAtHome';

export type LungHealthInput = {
  respiratory: RespiratoryProfile | null;
  lung: LungProfile | null;
  symptoms: SymptomHistory | null;
  peakFlow: PeakFlowReading[];
  xray: XrayResult | null;
};

export type LungHealth = {
  level: HealthLevel;
  /** 0 to 100, higher is better; null when there is nothing to go on yet. */
  score: number | null;
  factors: Factor[];
  tb: TbConcern;
  air: AirSensitivity;
  /** True when the person has not filled in the respiratory profile yet. */
  needsProfile: boolean;
  /** How many of the four sources (profile, check-ins, peak flow, X-ray) have data. */
  sources: number;
};

const LUNG_CONDITIONS = new Set([
  'asthma',
  'copd',
  'bronchiectasis',
  'post_tb_lung_disease',
  'interstitial_lung_disease',
  'other_lung_disease',
  'heart_disease',
]);
const TB_SYMPTOMS = new Set([
  'cough_2_weeks_or_more',
  'coughing_blood',
  'fever',
  'night_sweats',
  'weight_loss',
]);
const SYMPTOM_MAX = 12;

/** The latest entry by time, or null. */
function latest<T>(items: readonly T[], at: (item: T) => string): T | null {
  let best: T | null = null;
  for (const item of items) {
    if (best === null || Date.parse(at(item)) > Date.parse(at(best))) best = item;
  }
  return best;
}

/** True when the person has given at least one profile answer (a reset clears them all). */
export function hasAnswers(profile: RespiratoryProfile | null): profile is RespiratoryProfile {
  if (profile === null || profile.updated_at === null) return false;
  return (
    profile.smoking !== 'unknown' ||
    profile.conditions.length > 0 ||
    profile.smoke_exposure.length > 0 ||
    profile.triggers.length > 0 ||
    profile.inhalers.length > 0 ||
    profile.symptoms.length > 0
  );
}

export function lungHealth(input: LungHealthInput): LungHealth {
  const { respiratory, lung, symptoms, peakFlow, xray } = input;
  const factors: Factor[] = [];
  let score = 100;
  let level = 'good' as HealthLevel; // raised inside raise(), so not narrowed
  const raise = (to: HealthLevel) => {
    const order: HealthLevel[] = ['good', 'fair', 'watch', 'see_doctor'];
    if (order.indexOf(to) > order.indexOf(level)) level = to;
  };

  const hasProfile = hasAnswers(respiratory);
  const checkIn = symptoms ? latest(symptoms.entries, (e) => e.logged_at) : null;
  const reading = latest(peakFlow, (r) => r.measured_at);
  const xrayUsable = xray !== null && xray.decision_state !== 'rejected-quality' ? xray : null;
  const sources = [hasProfile, checkIn !== null, reading !== null, xrayUsable !== null].filter(
    Boolean,
  ).length;

  // TB signs: the WHO symptom screen and the Lung Check result.
  const reported = new Set(hasProfile ? respiratory.symptoms : []);
  const tbSymptomCount = [...reported].filter((s) => TB_SYMPTOMS.has(s)).length;
  if (reported.has('coughing_blood')) {
    factors.push({ key: 'coughingBlood', tone: 'danger' });
    raise('see_doctor');
    score -= 25;
  }
  if (tbSymptomCount > 0) {
    factors.push({ key: 'tbSymptoms', tone: 'danger', value: tbSymptomCount });
    raise('see_doctor');
    score -= Math.min(30, 10 * tbSymptomCount);
  }
  const onTreatment = lung?.tb_history === 'on_treatment';
  if (onTreatment) {
    factors.push({ key: 'tbTreatment', tone: 'warning' });
    raise('watch');
    score -= 10;
  }
  if (xrayUsable?.decision_state === 'screen-positive-research') {
    factors.push({
      key: 'xrayPositive',
      tone: 'danger',
      value: Math.round((xrayUsable.calibrated_score ?? 0) * 100),
    });
    raise('see_doctor');
    score -= 30;
  } else if (xrayUsable?.decision_state === 'abstain') {
    factors.push({ key: 'xrayUnclear', tone: 'warning' });
    raise('watch');
    score -= 10;
  } else if (xrayUsable?.decision_state === 'screen-negative-research') {
    factors.push({ key: 'xrayNegative', tone: 'success' });
  }

  // Peak flow zone, from the latest reading against the personal best.
  const pct = reading?.pct_personal_best ?? null;
  if (pct !== null) {
    if (pct < 50) {
      factors.push({ key: 'peakRed', tone: 'danger', value: Math.round(pct) });
      raise('see_doctor');
      score -= 30;
    } else if (pct < 80) {
      factors.push({ key: 'peakYellow', tone: 'warning', value: Math.round(pct) });
      raise('watch');
      score -= 15;
    } else {
      factors.push({ key: 'peakGreen', tone: 'success', value: Math.round(pct) });
    }
  }

  // Today's symptoms (latest check-in, 0 to 12) and how the week compares.
  if (checkIn) {
    const s = checkIn.score;
    score -= Math.round((s / SYMPTOM_MAX) * 40);
    if (s >= 9) {
      factors.push({ key: 'symptomsHeavy', tone: 'danger', value: s });
      raise('see_doctor');
    } else if (s >= 4) {
      factors.push({ key: 'symptomsSome', tone: 'warning', value: s });
      raise('watch');
    } else {
      factors.push({ key: 'symptomsLight', tone: 'success', value: s });
      if (s > 0) raise('fair');
    }
  }
  if (symptoms?.trend.direction === 'worse') {
    factors.push({ key: 'trendWorse', tone: 'warning' });
    raise('fair');
    score -= 5;
  } else if (symptoms?.trend.direction === 'better') {
    factors.push({ key: 'trendBetter', tone: 'success' });
  }
  const control = symptoms?.asthma_control?.control;
  if (control === 'uncontrolled') {
    factors.push({ key: 'asthmaUncontrolled', tone: 'danger' });
    raise('see_doctor');
    score -= 15;
  } else if (control === 'partly_controlled') {
    factors.push({ key: 'asthmaPartly', tone: 'warning' });
    raise('watch');
    score -= 8;
  } else if (control === 'well_controlled') {
    factors.push({ key: 'asthmaControlled', tone: 'success' });
  }

  // Long-term background from the profile.
  const chronic = hasProfile && respiratory.conditions.some((c) => LUNG_CONDITIONS.has(c));
  if (chronic) {
    factors.push({ key: 'chronicCondition', tone: 'info' });
    raise('fair');
    score -= 10;
  }
  const smoker = hasProfile && respiratory.smoking === 'current';
  if (smoker) {
    factors.push({ key: 'currentSmoker', tone: 'warning' });
    raise('fair');
    score -= 10;
  }
  if (hasProfile && respiratory.smoke_exposure.length > 0) {
    factors.push({ key: 'smokeAtHome', tone: 'warning' });
    raise('fair');
    score -= 5;
  }

  const tb: TbConcern = onTreatment
    ? 'on_treatment'
    : tbSymptomCount > 0 && xrayUsable?.decision_state === 'screen-positive-research'
      ? 'symptoms_and_xray'
      : xrayUsable?.decision_state === 'screen-positive-research'
        ? 'xray'
        : tbSymptomCount > 0
          ? 'symptoms'
          : 'none';

  const finalLevel: HealthLevel = sources === 0 ? 'unknown' : level;
  const air: AirSensitivity =
    finalLevel === 'see_doctor' || control === 'uncontrolled'
      ? 'high'
      : chronic ||
          smoker ||
          (hasProfile && respiratory.sensitive_group) ||
          finalLevel === 'watch' ||
          onTreatment
        ? 'sensitive'
        : 'normal';

  // Most serious first, then the rest in the order found.
  const rank: Record<Tone, number> = { danger: 0, warning: 1, info: 2, success: 3 };
  factors.sort((a, b) => rank[a.tone] - rank[b.tone]);

  return {
    level: finalLevel,
    score: sources === 0 ? null : Math.max(0, Math.min(100, score)),
    factors,
    tb,
    air,
    needsProfile: !hasProfile,
    sources,
  };
}

/** The latest usable Lung Check result among the person's uploads (newest first). */
export function latestXrayResult(
  uploads: readonly { received_at: string; result: XrayResult | null }[],
): XrayResult | null {
  const withResult = uploads.filter((u) => u.result !== null);
  return latest(withResult, (u) => u.received_at)?.result ?? null;
}
