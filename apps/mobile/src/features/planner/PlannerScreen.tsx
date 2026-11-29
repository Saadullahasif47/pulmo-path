import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import {
  type Certainty,
  type CertaintyReason,
  comparePlan,
  type GuidanceOut,
  type Limitation,
  type NoIndexReason,
  type OptionOut,
  type PlanComparison,
} from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { Locale, MessageKey } from '../../i18n/messages';
import { guidanceText } from './guidance';
import { roundedDeviceLocation } from './location';
import {
  ACTIVITIES,
  type Activity,
  CITIES,
  DURATIONS_MIN,
  planRequest,
  type Point,
  START_IN_HOURS,
} from './plan';

const ACTIVITY_TEXT: Record<Activity, MessageKey> = {
  rest: 'activity.rest',
  light: 'activity.light',
  moderate: 'activity.moderate',
  vigorous: 'activity.vigorous',
};
const CERTAINTY_TEXT: Record<Certainty, MessageKey> = {
  high: 'certainty.high',
  moderate: 'certainty.moderate',
  limited: 'certainty.limited',
  abstain: 'certainty.abstain',
};
const REASON_TEXT: Record<CertaintyReason, MessageKey> = {
  no_signed_profile: 'reason.no_signed_profile',
  forecast_error_not_assessed: 'reason.forecast_error_not_assessed',
  data_stale: 'reason.data_stale',
  planned_has_no_index: 'reason.planned_has_no_index',
  no_data_nearby: 'reason.no_data_nearby',
  source_suspect: 'reason.source_suspect',
};
const NO_INDEX_TEXT: Record<NoIndexReason, MessageKey> = {
  missing_interval: 'option.noIndex.missing_interval',
  indoor_not_measured: 'option.noIndex.indoor_not_measured',
  data_stale: 'option.noIndex.data_stale',
};
const LIMITATION_TEXT: Record<Limitation, MessageKey> = {
  relative_comparison_not_a_dose: 'limitation.relative_comparison_not_a_dose',
  not_a_personal_measurement: 'limitation.not_a_personal_measurement',
};

export function clockTime(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit' }).format(
    new Date(iso),
  );
}

/** Published EPA/WHO guidance for the planned hours (published-guidance-v1). */
export function GuidanceCard({ guidance, locale }: { guidance: GuidanceOut; locale: Locale }) {
  const text = (key: string, values?: Record<string, string | number>) =>
    guidanceText(locale, key, values);
  const lines = (prefix: string, codes: string[]) =>
    codes.map((code) => text(`${prefix}.${code}`)).filter((line): line is string => line !== null);
  const sensitive = lines('action', guidance.sensitive_groups);
  const everyone = lines('action', guidance.everyone_else);
  const tips = lines('tip', guidance.tips);
  return (
    <View style={styles.guidance} testID="guidance">
      <Text style={styles.guidanceLevel}>
        {text('level', {
          category: text(`category.${guidance.aqi_category}`) ?? guidance.aqi_category,
          value: guidance.pm25_ug_m3,
        })}
      </Text>
      <Text style={styles.guidanceHeading}>{text('heading.sensitive')}</Text>
      {sensitive.map((line) => (
        <Body key={line}>{`• ${line}`}</Body>
      ))}
      <Text style={styles.guidanceHeading}>{text('heading.everyone')}</Text>
      {everyone.length > 0 ? (
        everyone.map((line) => <Body key={line}>{`• ${line}`}</Body>)
      ) : (
        <Body>{text('noneForOthers') ?? ''}</Body>
      )}
      {tips.length > 0 ? (
        <>
          <Text style={styles.guidanceHeading}>{text('heading.tips')}</Text>
          {tips.map((line) => (
            <Body key={line}>{`• ${line}`}</Body>
          ))}
        </>
      ) : null}
      <Body tone="muted">{text('basis') ?? ''}</Body>
      <Body tone="muted">{text('source') ?? ''}</Body>
    </View>
  );
}

function Choices<T extends string | number>({
  options,
  selected,
  label,
  onSelect,
}: {
  options: readonly T[];
  selected: T | null;
  label: (option: T) => string;
  onSelect: (option: T) => void;
}) {
  return (
    <View style={styles.choices}>
      {options.map((option) => (
        <Button
          key={String(option)}
          label={label(option)}
          variant={option === selected ? 'primary' : 'secondary'}
          onPress={() => onSelect(option)}
        />
      ))}
    </View>
  );
}

/**
 * Shows the options in the server's display order. Nothing is highlighted, ranked as best or
 * called safe: which option to highlight for a person is the clinician's band (AQ-001, G2).
 */
export function PlannerScreen({
  onEmergency,
  onSignOut,
  now = () => new Date(),
}: {
  onEmergency: () => void;
  onSignOut: () => void;
  now?: () => Date;
}) {
  const { t, locale } = useI18n();
  const [startIn, setStartIn] = useState<number>(0);
  const [duration, setDuration] = useState<number>(60);
  const [activity, setActivity] = useState<Activity>('moderate');
  const [place, setPlace] = useState<{ point: Point; label: MessageKey | null } | null>(null);
  const [problem, setProblem] = useState<MessageKey | null>(null);
  const [result, setResult] = useState<PlanComparison | null>(null);
  const [busy, setBusy] = useState(false);

  const shareLocation = async () => {
    const point = await roundedDeviceLocation();
    if (point === null) {
      setProblem('planner.locationDenied');
      return;
    }
    setProblem(null);
    setPlace({ point, label: null });
  };

  const compare = async () => {
    if (place === null) return;
    setBusy(true);
    const outcome = await call(() =>
      comparePlan({ body: planRequest(now(), startIn, duration, activity, place.point) }),
    );
    setBusy(false);
    if (!outcome.ok) {
      setResult(null);
      setProblem(outcome.code === 'network' ? 'error.network' : 'error.generic');
      return;
    }
    setProblem(null);
    setResult(outcome.data);
  };

  const optionTitle = (option: OptionOut): string => {
    switch (option.kind) {
      case 'planned':
        return t('option.planned');
      case 'later':
        return t('option.later', { time: option.start ? clockTime(option.start, locale) : '' });
      case 'shorter':
        return t('option.shorter', { minutes: option.duration_min ?? '' });
      case 'lighter':
        return t('option.lighter', {
          activity: option.activity ? t(ACTIVITY_TEXT[option.activity]) : '',
        });
      case 'stay_in':
        return t('option.stayIn');
    }
  };

  const optionValue = (option: OptionOut): string | null => {
    if (option.relative_to_planned !== null) {
      return t('option.relative', { value: Math.round(option.relative_to_planned) });
    }
    return option.no_index_reason ? t(NO_INDEX_TEXT[option.no_index_reason]) : null;
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('planner.title')}</Title>
      <Body tone="muted">{t('planner.intro')}</Body>

      <Text style={styles.question}>{t('planner.when')}</Text>
      <Choices
        options={START_IN_HOURS}
        selected={startIn}
        label={(h) => (h === 0 ? t('planner.now') : t('planner.inHours', { hours: h }))}
        onSelect={setStartIn}
      />
      <Text style={styles.question}>{t('planner.duration')}</Text>
      <Choices
        options={DURATIONS_MIN}
        selected={duration}
        label={(m) => t('planner.minutes', { minutes: m })}
        onSelect={setDuration}
      />
      <Text style={styles.question}>{t('planner.activity')}</Text>
      <Choices
        options={ACTIVITIES}
        selected={activity}
        label={(a) => t(ACTIVITY_TEXT[a])}
        onSelect={setActivity}
      />
      <Text style={styles.question}>{t('planner.where')}</Text>
      <Button
        label={t('planner.useLocation')}
        variant={place !== null && place.label === null ? 'primary' : 'secondary'}
        onPress={() => void shareLocation()}
      />
      <Choices
        options={CITIES.map((city) => city.key)}
        selected={place?.label ?? null}
        label={(key) => t(key)}
        onSelect={(key) => {
          const city = CITIES.find((c) => c.key === key);
          if (city) setPlace({ point: city.point, label: key });
        }}
      />
      <Body tone="muted">{t('planner.locationNote')}</Body>
      <Button
        label={t('planner.compare')}
        onPress={() => void compare()}
        disabled={busy || place === null}
      />
      {problem ? <Body tone="error">{t(problem)}</Body> : null}

      {result ? (
        <View style={styles.result}>
          <Title>{t('planner.results')}</Title>
          {result.guidance ? <GuidanceCard guidance={result.guidance} locale={locale} /> : null}
          <Text style={styles.certainty}>{t(CERTAINTY_TEXT[result.certainty])}</Text>
          {result.certainty_reasons.map((reason) => (
            <Body key={reason} tone="muted">
              {t(REASON_TEXT[reason])}
            </Body>
          ))}
          {result.options.map((option, index) => {
            const value = optionValue(option);
            return (
              <View key={`${option.kind}-${index}`} style={styles.option}>
                <Text style={styles.optionTitle}>{optionTitle(option)}</Text>
                {value ? <Text style={styles.optionValue}>{value}</Text> : null}
              </View>
            );
          })}
          {result.limitations.map((limitation) => (
            <Body key={limitation} tone="muted">
              {t(LIMITATION_TEXT[limitation])}
            </Body>
          ))}
          {result.data_as_of ? (
            <Body tone="muted">
              {t('planner.dataAsOf', { time: clockTime(result.data_as_of, locale) })}
            </Body>
          ) : null}
          {result.source?.attribution ? (
            <Body tone="muted">
              {t('planner.source', { attribution: result.source.attribution })}
            </Body>
          ) : null}
        </View>
      ) : null}

      <Button label={t('planner.signOut')} variant="secondary" onPress={onSignOut} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  question: { fontSize: type.body, fontWeight: '600', color: colors.text },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  result: {
    gap: spacing.sm,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingTop: spacing.md,
  },
  certainty: { fontSize: type.body, fontWeight: '700', color: colors.text },
  guidance: {
    gap: spacing.xs,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
  },
  guidanceLevel: { fontSize: type.body, fontWeight: '700', color: colors.text },
  guidanceHeading: {
    fontSize: type.body,
    fontWeight: '600',
    color: colors.text,
    marginTop: spacing.sm,
  },
  option: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
    gap: spacing.xs,
  },
  optionTitle: { fontSize: type.body, fontWeight: '600', color: colors.text },
  optionValue: { fontSize: type.body, color: colors.text },
});
