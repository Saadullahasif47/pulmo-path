import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { myXrayUploads, type XrayResult, type XrayUpload } from '../../api/generated';
import {
  Badge,
  Body,
  Button,
  Card,
  FadeIn,
  Icon,
  Loading,
  Screen,
  Title,
} from '../../design-system/components';
import { colors, motion, radius, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { Locale } from '../../i18n/messages';
import { XrayResultView } from './XrayResultView';
import { xrayText } from './xrayText';

/**
 * Made-up values that only show what a result screen looks like (always shown under the
 * "EXAMPLE ONLY" banner; never stored, never presented as anyone's result).
 */
export const EXAMPLE_RESULT: XrayResult = {
  decision_state: 'screen-positive-research',
  quality_reasons: [],
  calibrated_score: 0.82,
  zone_probabilities: { RU: 0.81, RM: 0.34, RL: 0.08, LU: 0.62, LM: 0.12, LL: 0.05 },
  involved_zone_count: 2,
  model_version: 'example-not-a-model',
};

function sentOn(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(iso),
  );
}

const DECISION_TONE: Record<
  XrayResult['decision_state'],
  'danger' | 'success' | 'warning' | 'info'
> = {
  'screen-positive-research': 'danger',
  'screen-negative-research': 'success',
  abstain: 'warning',
  'rejected-quality': 'info',
};

/**
 * The person's own uploads. The newest result comes first in full (decision, score bar, zone
 * map), with a chart of the scores over time when there is more than one; then every upload,
 * newest first, each with its status and a short result.
 */
export function MyXraysScreen({
  onEmergency,
  onAddXray,
}: {
  onEmergency: () => void;
  onAddXray: () => void;
}) {
  const { t, locale } = useI18n();
  const text = (key: string, values?: Record<string, string | number>) =>
    xrayText(locale, key, values) ?? '';
  const [uploads, setUploads] = useState<XrayUpload[] | null>(null);
  const [problem, setProblem] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [showExample, setShowExample] = useState(false);

  const newestFirst = [...(uploads ?? [])].sort(
    (a, b) => Date.parse(b.received_at) - Date.parse(a.received_at),
  );
  const latest = newestFirst[0] ?? null;
  // Oldest first, so the chart reads left to right like time.
  const scored = newestFirst
    .filter((u) => u.result?.calibrated_score !== null && u.result?.calibrated_score !== undefined)
    .reverse()
    .slice(-10);

  useEffect(() => {
    let active = true;
    void call(() => myXrayUploads()).then((result) => {
      if (!active) return;
      if (result.ok) setUploads(result.data);
      else setProblem(true);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{text('myXrays')}</Title>
      {latest?.result ? (
        <FadeIn>
          <Text style={styles.section}>{text('latestResult')}</Text>
          <XrayResultView result={latest.result} locale={locale} />
        </FadeIn>
      ) : latest ? (
        <Card style={styles.waiting} testID="latest-waiting">
          <Icon name="timer-sand" size={32} color={colors.primary} />
          <Text style={styles.itemTitle}>
            {text('received', { date: sentOn(latest.received_at, locale) })}
          </Text>
          <Body tone="muted">{text(`status.${latest.status}`)}</Body>
        </Card>
      ) : null}
      {scored.length > 1 ? (
        <Card testID="score-history">
          <Text style={styles.section}>{text('scoreHistory')}</Text>
          <View style={styles.chart}>
            {scored.map((upload) => {
              const score = upload.result?.calibrated_score ?? 0;
              return (
                <View key={upload.upload_id} style={styles.barSlot}>
                  <Text style={styles.barValue}>{Math.round(score * 100)}</Text>
                  <View
                    style={[
                      styles.bar,
                      {
                        height: `${Math.max(6, score * 100)}%`,
                        backgroundColor:
                          upload.result?.decision_state === 'screen-positive-research'
                            ? colors.emergency
                            : colors.primary,
                      },
                    ]}
                  />
                </View>
              );
            })}
          </View>
          <Body tone="muted">{text('scoreHistoryLegend')}</Body>
        </Card>
      ) : null}
      <Button label={text('addXray')} icon="camera-plus-outline" onPress={onAddXray} />
      {uploads === null && !problem ? <Loading label={t('common.loading')} /> : null}
      {problem ? <Body tone="error">{t('error.generic')}</Body> : null}
      {uploads !== null && uploads.length === 0 ? (
        <Card style={styles.empty}>
          <Icon name="image-off-outline" size={40} color={colors.muted} />
          <Body tone="muted">{text('empty')}</Body>
        </Card>
      ) : null}
      {newestFirst.length > 0 ? <Text style={styles.section}>{text('allUploads')}</Text> : null}
      {newestFirst.map((upload, index) => (
        <FadeIn key={upload.upload_id} delay={index * motion.stagger}>
          <Card>
            <View style={styles.itemHeader}>
              <View style={styles.itemIcon}>
                <Icon name="file-image-outline" size={22} color={colors.blue} />
              </View>
              <View style={styles.itemText}>
                <Text style={styles.itemTitle}>
                  {text('received', { date: sentOn(upload.received_at, locale) })}
                </Text>
                {upload.result ? (
                  <Badge
                    tone={DECISION_TONE[upload.result.decision_state]}
                    label={text(`decision.${upload.result.decision_state}`)}
                  />
                ) : (
                  <Body tone="muted">{text(`status.${upload.status}`)}</Body>
                )}
              </View>
            </View>
            {upload.result ? (
              open === upload.upload_id ? (
                <XrayResultView result={upload.result} locale={locale} />
              ) : (
                <Button
                  label={text('open')}
                  variant="ghost"
                  icon="chevron-down"
                  onPress={() => setOpen(upload.upload_id)}
                />
              )
            ) : null}
          </Card>
        </FadeIn>
      ))}
      <Button
        label={text('example')}
        variant="ghost"
        icon="eye-outline"
        onPress={() => setShowExample((shown) => !shown)}
      />
      {showExample ? <XrayResultView result={EXAMPLE_RESULT} locale={locale} example /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  empty: { alignItems: 'center', paddingVertical: spacing.xl },
  itemHeader: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  itemIcon: {
    width: 44,
    height: 44,
    borderRadius: radius.md,
    backgroundColor: `${colors.blue}1A`,
    alignItems: 'center',
    justifyContent: 'center',
  },
  itemText: { flex: 1 },
  itemTitle: { fontSize: type.body, fontWeight: '700', color: colors.text },
  section: { fontSize: type.subtitle - 2, fontWeight: '800', color: colors.text },
  waiting: { alignItems: 'center', gap: spacing.sm, paddingVertical: spacing.lg },
  chart: {
    flexDirection: 'row',
    height: 140,
    alignItems: 'flex-end',
    gap: spacing.sm,
    paddingTop: spacing.md,
  },
  barSlot: { flex: 1, height: '100%', justifyContent: 'flex-end', alignItems: 'center', gap: 2 },
  barValue: { fontSize: type.caption, fontWeight: '700', color: colors.muted },
  bar: { width: '100%', borderRadius: 6 },
});
