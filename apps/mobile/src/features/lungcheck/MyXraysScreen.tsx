import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { myXrayUploads, type XrayResult, type XrayUpload } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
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

/** The person's own uploads, newest first, each with its status or result. */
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
      <Body tone="error">{t('research.notice')}</Body>
      <Button label={text('addXray')} onPress={onAddXray} />
      {uploads === null && !problem ? <Body tone="muted">{t('common.loading')}</Body> : null}
      {problem ? <Body tone="error">{t('error.generic')}</Body> : null}
      {uploads !== null && uploads.length === 0 ? <Body>{text('empty')}</Body> : null}
      {(uploads ?? []).map((upload) => (
        <View key={upload.upload_id} style={styles.item}>
          <Text style={styles.itemTitle}>
            {text('received', { date: sentOn(upload.received_at, locale) })}
          </Text>
          <Body tone="muted">{text(`status.${upload.status}`)}</Body>
          {upload.result ? (
            open === upload.upload_id ? (
              <XrayResultView result={upload.result} locale={locale} />
            ) : (
              <Button
                label={text('open')}
                variant="secondary"
                onPress={() => setOpen(upload.upload_id)}
              />
            )
          ) : null}
        </View>
      ))}
      <Button
        label={text('example')}
        variant="secondary"
        onPress={() => setShowExample((shown) => !shown)}
      />
      {showExample ? <XrayResultView result={EXAMPLE_RESULT} locale={locale} example /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  item: {
    gap: spacing.xs,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
  },
  itemTitle: { fontSize: type.body, fontWeight: '600', color: colors.text },
});
