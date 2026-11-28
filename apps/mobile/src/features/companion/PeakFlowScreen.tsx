import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { call } from '../../api/errors';
import { addPeakFlow, peakFlow, type PeakFlowReading } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, MIN_TOUCH, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { Locale, MessageKey } from '../../i18n/messages';

// Physical bounds of the schema (peak_flow_logs.pef_l_min), not a clinical plausibility range.
export const MIN_PEF = 50;
export const MAX_PEF = 900;

type Pending = { client_event_id: string; measured_at: string; pef_l_min: number };

function when(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

/**
 * Records peak-flow readings. Each reading gets its own client event ID when entered, so a
 * retry after a lost connection is stored once (S24). Zones come only from the patient's own
 * clinician-set action plan (AP-001, pending), so none are shown.
 */
export function PeakFlowScreen({
  onEmergency,
  now = () => new Date(),
  newId = randomUUID,
}: {
  onEmergency: () => void;
  now?: () => Date;
  newId?: () => string;
}) {
  const { t, locale } = useI18n();
  const [text, setText] = useState('');
  const [pending, setPending] = useState<Pending | null>(null);
  const [readings, setReadings] = useState<PeakFlowReading[]>([]);
  const [message, setMessage] = useState<{ key: MessageKey; tone?: 'error' } | null>(null);

  const reload = useCallback(async () => {
    const result = await call(() => peakFlow({ query: { limit: 30 } }));
    if (result.ok) setReadings(result.data);
  }, []);

  useEffect(() => {
    let active = true;
    void call(() => peakFlow({ query: { limit: 30 } })).then((result) => {
      if (active && result.ok) setReadings(result.data);
    });
    return () => {
      active = false;
    };
  }, []);

  const send = async (entry: Pending) => {
    const result = await call(() => addPeakFlow({ body: entry }));
    if (!result.ok) {
      const key: MessageKey =
        result.code === 'network'
          ? 'error.network'
          : result.code === 'measured_in_future'
            ? 'error.clock'
            : 'error.generic';
      setMessage({ key, tone: 'error' });
      if (result.code !== 'network') setPending(null); // only a lost connection is retried
      return;
    }
    setPending(null);
    setText('');
    setMessage({ key: 'peakFlow.saved' });
    await reload();
  };

  const save = () => {
    const value = Number(text.trim());
    if (!/^\d+$/.test(text.trim()) || value < MIN_PEF || value > MAX_PEF) {
      setMessage({ key: 'peakFlow.invalid', tone: 'error' });
      return;
    }
    // A retry of the same unsent reading keeps its ID; a new reading gets a new one.
    const entry =
      pending !== null && pending.pef_l_min === value
        ? pending
        : { client_event_id: newId(), measured_at: now().toISOString(), pef_l_min: value };
    setPending(entry);
    void send(entry);
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('peakFlow.title')}</Title>
      <Text style={styles.label}>{t('peakFlow.reading')}</Text>
      <TextInput
        accessibilityLabel={t('peakFlow.reading')}
        inputMode="numeric"
        keyboardType="number-pad"
        maxLength={3}
        value={text}
        onChangeText={setText}
        style={styles.input}
      />
      <Button label={t('peakFlow.save')} onPress={save} />
      {message ? <Body tone={message.tone}>{t(message.key)}</Body> : null}
      <Body tone="muted">{t('peakFlow.noZones')}</Body>
      <Title>{t('peakFlow.recent')}</Title>
      {readings.length === 0 ? <Body tone="muted">{t('peakFlow.none')}</Body> : null}
      {readings.map((reading) => (
        <View key={reading.id} style={styles.reading}>
          <Text style={styles.value}>
            {t('peakFlow.entry', {
              value: reading.pef_l_min,
              time: when(reading.measured_at, locale),
            })}
          </Text>
          {reading.pct_personal_best !== null ? (
            <Text style={styles.label}>
              {t('peakFlow.pct', { pct: reading.pct_personal_best })}
            </Text>
          ) : null}
        </View>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: type.body, color: colors.text },
  value: { fontSize: type.body, fontWeight: '600', color: colors.text },
  input: {
    minHeight: MIN_TOUCH,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    paddingHorizontal: spacing.md,
    fontSize: type.body,
  },
  reading: { borderBottomWidth: 1, borderBottomColor: colors.border, paddingVertical: spacing.sm },
});
