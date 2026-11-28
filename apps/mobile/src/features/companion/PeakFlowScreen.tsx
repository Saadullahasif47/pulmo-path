import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { call } from '../../api/errors';
import { addPeakFlow, peakFlow, type PeakFlowReading } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, MIN_TOUCH, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { Locale, MessageKey } from '../../i18n/messages';
import { secureKeyValueStore } from '../../storage/secureKeyValueStore';
import { type FlushReport, Outbox, type SendResult } from '../../sync/outbox';

// Physical bounds of the schema (peak_flow_logs.pef_l_min), not a clinical plausibility range.
export const MIN_PEF = 50;
export const MAX_PEF = 900;

export type PeakFlowEntry = { client_event_id: string; measured_at: string; pef_l_min: number };

export function peakFlowOutbox(): Outbox<PeakFlowEntry> {
  return new Outbox<PeakFlowEntry>(secureKeyValueStore, 'peak-flow');
}

function when(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

/**
 * Records peak-flow readings. Each reading is kept in the encrypted on-phone outbox first, then
 * sent; without a connection it waits and is sent later, oldest first, with its own client event
 * ID, so it is stored once (S24). Zones come only from the patient's own clinician-set action
 * plan (AP-001, pending), so none are shown.
 */
export function PeakFlowScreen({
  onEmergency,
  now = () => new Date(),
  newId = randomUUID,
  outbox: providedOutbox,
}: {
  onEmergency: () => void;
  now?: () => Date;
  newId?: () => string;
  outbox?: Outbox<PeakFlowEntry>;
}) {
  const { t, locale } = useI18n();
  const [outbox] = useState(() => providedOutbox ?? peakFlowOutbox());
  const [text, setText] = useState('');
  const [readings, setReadings] = useState<PeakFlowReading[]>([]);
  const [waiting, setWaiting] = useState(0);
  const [message, setMessage] = useState<{ key: MessageKey; tone?: 'error' } | null>(null);

  // Send what is waiting, then show the server's list. Returns the flush report.
  const sync = useCallback(async (): Promise<FlushReport & { rejectedCode: string | null }> => {
    let rejectedCode: string | null = null;
    const report = await outbox.flush(async (entry): Promise<SendResult> => {
      const result = await call(() => addPeakFlow({ body: entry }));
      if (result.ok) return 'sent';
      if (result.code === 'network') return 'retry_later';
      rejectedCode = result.code;
      return 'rejected';
    });
    const listed = await call(() => peakFlow({ query: { limit: 30 } }));
    return { ...report, rejectedCode, ...(listed.ok ? { listed: listed.data } : {}) };
  }, [outbox]);

  const show = useCallback(
    (report: FlushReport & { rejectedCode: string | null; listed?: PeakFlowReading[] }) => {
      if (report.listed) setReadings(report.listed);
      setWaiting(report.waiting);
      if (report.rejectedCode !== null) {
        const key =
          report.rejectedCode === 'measured_in_future' ? 'error.clock' : 'peakFlow.dropped';
        setMessage({ key, tone: 'error' });
      }
    },
    [],
  );

  useEffect(() => {
    let active = true;
    void sync().then((report) => {
      if (active) show(report);
    });
    return () => {
      active = false;
    };
  }, [sync, show]);

  const save = async () => {
    const value = Number(text.trim());
    if (!/^\d+$/.test(text.trim()) || value < MIN_PEF || value > MAX_PEF) {
      setMessage({ key: 'peakFlow.invalid', tone: 'error' });
      return;
    }
    const entry = { client_event_id: newId(), measured_at: now().toISOString(), pef_l_min: value };
    if ((await outbox.add(entry)) === 'full') {
      setMessage({ key: 'peakFlow.outboxFull', tone: 'error' });
      return;
    }
    setText('');
    const report = await sync();
    setMessage(report.waiting > 0 ? { key: 'peakFlow.savedOffline' } : { key: 'peakFlow.saved' });
    show(report);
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
      <Button label={t('peakFlow.save')} onPress={() => void save()} />
      {waiting > 0 ? <Body tone="muted">{t('peakFlow.waiting', { count: waiting })}</Body> : null}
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
