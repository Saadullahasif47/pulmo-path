import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { addSymptoms, symptomHistory, type SymptomHistory } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import { secureKeyValueStore } from '../../storage/secureKeyValueStore';
import { Outbox, type SendResult } from '../../sync/outbox';
import { type HealthKey, healthText } from './healthText';

type Level = 0 | 1 | 2 | 3;
const LEVELS: Level[] = [0, 1, 2, 3];
const SYMPTOMS = ['wheeze', 'cough', 'breathlessness', 'chest_tightness'] as const;
type Symptom = (typeof SYMPTOMS)[number];
export const MAX_SCORE = 12;
const CHART_DAYS = 14;

export type CheckIn = {
  client_event_id: string;
  logged_at: string;
  wheeze: number;
  cough: number;
  breathlessness: number;
  chest_tightness: number;
  night_waking: boolean;
  activity_limited: boolean;
  reliever_uses: number;
};

export function healthOutbox(): Outbox<CheckIn> {
  return new Outbox<CheckIn>(secureKeyValueStore, 'health-check');
}

/** One bar per Pakistan calendar day (the latest check-in of the day), oldest first. */
export function dailyScores(history: SymptomHistory, today: Date): (number | null)[] {
  const pakistanDay = (d: Date) => new Date(d.getTime() + 5 * 3600_000).toISOString().slice(0, 10);
  const latest = new Map<string, { at: number; score: number }>();
  for (const entry of history.entries) {
    const at = Date.parse(entry.logged_at);
    const day = pakistanDay(new Date(at));
    const seen = latest.get(day);
    if (!seen || seen.at < at) latest.set(day, { at, score: entry.score });
  }
  return Array.from({ length: CHART_DAYS }, (_, i) => {
    const day = pakistanDay(new Date(today.getTime() - (CHART_DAYS - 1 - i) * 86400_000));
    return latest.get(day)?.score ?? null;
  });
}

/**
 * The daily health check: four symptoms (none to severe), night waking, activity limitation and
 * reliever use (times, never doses). Saved in the encrypted on-phone outbox first, then sent
 * (S24). Shows the last 2 weeks, the week-on-week trend and, for asthma, the GINA symptom-control
 * check computed by the server (decision log 2026-11-30).
 */
export function HealthCheckScreen({
  onEmergency,
  now = () => new Date(),
  newId = randomUUID,
  outbox: providedOutbox,
}: {
  onEmergency: () => void;
  now?: () => Date;
  newId?: () => string;
  outbox?: Outbox<CheckIn>;
}) {
  const { locale } = useI18n();
  const text = (key: HealthKey, values?: Record<string, string | number>) =>
    healthText(locale, key, values);
  const [outbox] = useState(() => providedOutbox ?? healthOutbox());
  const [levels, setLevels] = useState<Record<Symptom, Level>>({
    wheeze: 0,
    cough: 0,
    breathlessness: 0,
    chest_tightness: 0,
  });
  const [nightWaking, setNightWaking] = useState(false);
  const [activityLimited, setActivityLimited] = useState(false);
  const [reliever, setReliever] = useState(0);
  const [history, setHistory] = useState<SymptomHistory | null>(null);
  const [message, setMessage] = useState<{ key: HealthKey; tone?: 'error' } | null>(null);

  // Send what is waiting, then fetch the history. Returns what happened; state is set by callers.
  const sync = useCallback(async () => {
    let rejected = false;
    const report = await outbox.flush(async (entry): Promise<SendResult> => {
      const result = await call(() => addSymptoms({ body: entry }));
      if (result.ok) return 'sent';
      if (result.code === 'network') return 'retry_later';
      rejected = true;
      return 'rejected';
    });
    const listed = await call(() => symptomHistory());
    return { waiting: report.waiting, rejected, history: listed.ok ? listed.data : null };
  }, [outbox]);

  const show = useCallback((found: { rejected: boolean; history: SymptomHistory | null }) => {
    if (found.history) setHistory(found.history);
    if (found.rejected) setMessage({ key: 'dropped', tone: 'error' });
  }, []);

  useEffect(() => {
    let active = true;
    void sync().then((found) => {
      if (active) show(found);
    });
    return () => {
      active = false;
    };
  }, [sync, show]);

  const save = async () => {
    const entry: CheckIn = {
      client_event_id: newId(),
      logged_at: now().toISOString(),
      ...levels,
      night_waking: nightWaking,
      activity_limited: activityLimited,
      reliever_uses: reliever,
    };
    if ((await outbox.add(entry)) === 'full') {
      setMessage({ key: 'outboxFull', tone: 'error' });
      return;
    }
    const found = await sync();
    setMessage(found.waiting > 0 ? { key: 'savedOffline' } : { key: 'saved' });
    show(found);
  };

  const yesNo = (value: boolean, set: (v: boolean) => void) => (
    <View style={styles.choices}>
      <Button
        label={text('yes')}
        variant={value ? 'primary' : 'secondary'}
        onPress={() => set(true)}
      />
      <Button
        label={text('no')}
        variant={value ? 'secondary' : 'primary'}
        onPress={() => set(false)}
      />
    </View>
  );

  const scores = history ? dailyScores(history, now()) : [];
  const control = history?.asthma_control ?? null;

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{text('title')}</Title>
      <Body tone="muted">{text('intro')}</Body>

      {SYMPTOMS.map((symptom) => (
        <View key={symptom} style={styles.block}>
          <Text style={styles.question}>{text(`symptom.${symptom}`)}</Text>
          <View style={styles.choices}>
            {LEVELS.map((level) => (
              <Button
                key={level}
                label={text(`level.${level}`)}
                variant={levels[symptom] === level ? 'primary' : 'secondary'}
                onPress={() => setLevels((current) => ({ ...current, [symptom]: level }))}
              />
            ))}
          </View>
        </View>
      ))}

      <Text style={styles.question}>{text('nightWaking')}</Text>
      {yesNo(nightWaking, setNightWaking)}
      <Text style={styles.question}>{text('activityLimited')}</Text>
      {yesNo(activityLimited, setActivityLimited)}

      <Text style={styles.question}>{text('reliever')}</Text>
      <Body tone="muted">{text('relieverHint')}</Body>
      <View style={styles.choices}>
        <Button
          label="−"
          variant="secondary"
          onPress={() => setReliever((n) => Math.max(0, n - 1))}
        />
        <Text style={styles.count} testID="reliever-count">
          {reliever}
        </Text>
        <Button
          label="+"
          variant="secondary"
          onPress={() => setReliever((n) => Math.min(50, n + 1))}
        />
      </View>

      <Button label={text('save')} onPress={() => void save()} />
      {message ? <Body tone={message.tone}>{text(message.key)}</Body> : null}

      {history ? (
        <View style={styles.block}>
          <Text style={styles.heading}>{text('history')}</Text>
          <View style={styles.chart} testID="chart">
            {scores.map((score, i) => (
              <View key={i} style={styles.barSlot}>
                <View
                  testID={score === null ? 'bar-empty' : 'bar'}
                  style={[
                    styles.bar,
                    score === null
                      ? styles.barEmpty
                      : { height: `${Math.max(4, (score / MAX_SCORE) * 100)}%` },
                  ]}
                />
              </View>
            ))}
          </View>
          <Body tone="muted">{text('chartLegend')}</Body>
          <Body>{text(`trend.${history.trend.direction}`)}</Body>
          {history.trend.last_7_days_average !== null &&
          history.trend.previous_7_days_average !== null ? (
            <Body tone="muted">
              {text('trend.averages', {
                now: history.trend.last_7_days_average,
                before: history.trend.previous_7_days_average,
              })}
            </Body>
          ) : null}
        </View>
      ) : null}

      {control ? (
        <View style={styles.card} testID="asthma-control">
          <Text style={styles.heading}>{text('asthma.title')}</Text>
          <Text style={styles.control}>{text(`asthma.${control.control}`)}</Text>
          {control.daytime_symptoms_more_than_twice_a_week ? (
            <Body>{`• ${text('asthma.daytime')}`}</Body>
          ) : null}
          {control.any_night_waking ? <Body>{`• ${text('asthma.waking')}`}</Body> : null}
          {control.reliever_more_than_twice_a_week ? (
            <Body>{`• ${text('asthma.reliever')}`}</Body>
          ) : null}
          {control.any_activity_limitation ? <Body>{`• ${text('asthma.activity')}`}</Body> : null}
          {control.control !== 'well_controlled' ? <Body>{text('asthma.review')}</Body> : null}
          <Body tone="muted">{text('asthma.source', { days: control.days_logged })}</Body>
        </View>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  block: { gap: spacing.sm },
  question: { fontSize: type.body, fontWeight: '600', color: colors.text, marginTop: spacing.sm },
  heading: { fontSize: type.body, fontWeight: '700', color: colors.text },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  count: {
    fontSize: type.body + 4,
    fontWeight: '700',
    color: colors.text,
    minWidth: 32,
    textAlign: 'center',
  },
  chart: { flexDirection: 'row', height: 96, alignItems: 'flex-end', gap: 3 },
  barSlot: { flex: 1, height: '100%', justifyContent: 'flex-end' },
  bar: { backgroundColor: colors.text, borderRadius: 2 },
  barEmpty: { height: 2, backgroundColor: colors.border },
  card: {
    gap: spacing.xs,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
  },
  control: { fontSize: type.body + 2, fontWeight: '700', color: colors.text },
});
