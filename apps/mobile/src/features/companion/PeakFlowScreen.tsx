import { randomUUID } from 'expo-crypto';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { addPeakFlow, peakFlow, type PeakFlowReading } from '../../api/generated';
import {
  Body,
  Button,
  Card,
  FadeIn,
  Field,
  Icon,
  Notice,
  Screen,
  Subtitle,
  Title,
} from '../../design-system/components';
import { colors, motion, radius, spacing, type } from '../../design-system/tokens';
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
      <Card>
        <Field
          label={t('peakFlow.reading')}
          inputMode="numeric"
          keyboardType="number-pad"
          maxLength={3}
          placeholder="350"
          value={text}
          onChangeText={setText}
          style={styles.big}
        />
        <Button label={t('peakFlow.save')} icon="plus-circle-outline" onPress={() => void save()} />
      </Card>
      {waiting > 0 ? (
        <Notice icon="cloud-upload-outline" tone="info">
          {t('peakFlow.waiting', { count: waiting })}
        </Notice>
      ) : null}
      {message ? <Body tone={message.tone}>{t(message.key)}</Body> : null}
      <Body tone="muted">{t('peakFlow.noZones')}</Body>
      <Subtitle>{t('peakFlow.recent')}</Subtitle>
      {readings.length === 0 ? <Body tone="muted">{t('peakFlow.none')}</Body> : null}
      {readings.map((reading, index) => (
        <FadeIn key={reading.id} delay={index * motion.stagger}>
          <Card style={styles.reading}>
            <View style={styles.readingIcon}>
              <Icon name="speedometer" size={22} color={colors.violet} />
            </View>
            <View style={styles.readingText}>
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
          </Card>
        </FadeIn>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: type.small, color: colors.muted },
  value: { fontSize: type.body, fontWeight: '700', color: colors.text },
  big: { fontSize: type.title, fontWeight: '800', textAlign: 'center' },
  reading: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  readingIcon: {
    width: 44,
    height: 44,
    borderRadius: radius.md,
    backgroundColor: `${colors.violet}1A`,
    alignItems: 'center',
    justifyContent: 'center',
  },
  readingText: { flex: 1, gap: 2 },
});
