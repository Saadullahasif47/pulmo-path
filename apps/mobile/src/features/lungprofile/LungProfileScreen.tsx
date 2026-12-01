import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { call } from '../../api/errors';
import { type LungProfile, lungProfile, setLungProfile } from '../../api/generated';
import {
  Badge,
  Body,
  Button,
  Card,
  Choice,
  Notice,
  Screen,
  Subtitle,
  Title,
} from '../../design-system/components';
import { spacing } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { xrayText } from '../lungcheck/xrayText';
import { RespiratoryProfileForm } from './RespiratoryProfileForm';

type TbHistory = LungProfile['tb_history'];

// The plan's categories (Section 5.4b item 1), in the order a person would think of them.
const TB_OPTIONS: { value: TbHistory; text: MessageKey }[] = [
  { value: 'never', text: 'tb.never' },
  { value: 'on_treatment', text: 'tb.on_treatment' },
  { value: 'treated_lt_2y', text: 'tb.treated_lt_2y' },
  { value: 'treated_ge_2y', text: 'tb.treated_ge_2y' },
  { value: 'unknown', text: 'tb.unknown' },
];

/**
 * TB history, self-reported. On TB treatment, the care and referral message comes first
 * (REF-001, S49); until the doctor signs its wording, a notice says where it will appear.
 * No tier is calculated until the rule table is signed (S47).
 */
export function LungProfileScreen({
  onEmergency,
  onAddXray,
  onMyXrays,
}: {
  onEmergency: () => void;
  onAddXray?: () => void;
  onMyXrays?: () => void;
}) {
  const { t, locale } = useI18n();
  const [profile, setProfile] = useState<LungProfile | null>(null);
  const [choice, setChoice] = useState<TbHistory | null>(null);
  const [message, setMessage] = useState<{ key: MessageKey; tone?: 'error' } | null>(null);

  useEffect(() => {
    let active = true;
    void call(() => lungProfile()).then((result) => {
      if (!active) return;
      if (result.ok) {
        setProfile(result.data);
        setChoice(result.data.tb_history);
      } else {
        setMessage({
          key: result.code === 'network' ? 'error.network' : 'error.generic',
          tone: 'error',
        });
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const save = async () => {
    if (choice === null) return;
    const result = await call(() => setLungProfile({ body: { tb_history: choice } }));
    if (!result.ok) {
      setMessage({
        key: result.code === 'network' ? 'error.network' : 'error.generic',
        tone: 'error',
      });
      return;
    }
    setProfile(result.data);
    setMessage({ key: 'profile.saved' });
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('profile.title')}</Title>
      {profile?.care_referral_first ? (
        <Notice icon="hospital-box-outline" tone="danger">
          {t('profile.referralPending')}
        </Notice>
      ) : null}
      {onAddXray || onMyXrays ? (
        <View style={styles.row}>
          {onAddXray ? (
            <View style={styles.half}>
              <Button
                label={xrayText(locale, 'addXray') ?? ''}
                icon="camera-outline"
                onPress={onAddXray}
              />
            </View>
          ) : null}
          {onMyXrays ? (
            <View style={styles.half}>
              <Button
                label={xrayText(locale, 'myXrays') ?? ''}
                variant="ghost"
                icon="image-multiple-outline"
                onPress={onMyXrays}
              />
            </View>
          ) : null}
        </View>
      ) : null}
      <Card>
        <Subtitle>{t('profile.tbQuestion')}</Subtitle>
        <View style={{ gap: spacing.sm }}>
          {TB_OPTIONS.map((option) => (
            <Choice
              key={option.value}
              label={t(option.text)}
              selected={option.value === choice}
              onPress={() => setChoice(option.value)}
            />
          ))}
        </View>
        <Button
          label={t('profile.save')}
          icon="content-save-outline"
          onPress={() => void save()}
          disabled={choice === null}
        />
        {message ? <Body tone={message.tone}>{t(message.key)}</Body> : null}
        {profile ? (
          <Badge
            tone={profile.tb_history_source === 'clinician_confirmed' ? 'success' : 'info'}
            label={t(
              profile.tb_history_source === 'clinician_confirmed'
                ? 'profile.clinicianConfirmed'
                : 'profile.selfReport',
            )}
          />
        ) : null}
      </Card>
      <RespiratoryProfileForm />
      <Body tone="muted">{t('profile.noTier')}</Body>
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: spacing.sm },
  half: { flex: 1 },
});
