import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import {
  type LungProfile,
  lungProfile,
  type RespiratoryProfile,
  setLungProfile,
  setRespiratoryProfile,
  type XrayResult,
} from '../../api/generated';
import {
  Badge,
  Body,
  Button,
  Card,
  Choice,
  Icon,
  Screen,
  Subtitle,
  Title,
} from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { XrayResultView } from '../lungcheck/XrayResultView';
import { xrayText } from '../lungcheck/xrayText';
import { hasAnswers, type LungHealth } from '../summary/lungHealth';
import { LungHealthCard } from '../summary/LungHealthCard';
import { summaryText } from '../summary/summaryText';
import { type ProfileKey, profileText } from './profileText';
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
 * My lung profile. The person's results come first: the Lung Health Summary (built from the
 * profile, check-ins, peak flow and the latest X-ray), the latest Lung Check result with its
 * visuals, then what the profile says. "Update profile" (or "Create your lung profile" when there
 * is none yet) opens the questions; saving closes them and scrolls back to the new summary.
 */
export function LungProfileScreen({
  onEmergency,
  onAddXray,
  onMyXrays,
  health = null,
  respiratory = null,
  latestXray = null,
  onChanged,
}: {
  onEmergency: () => void;
  onAddXray?: () => void;
  onMyXrays?: () => void;
  health?: LungHealth | null;
  respiratory?: RespiratoryProfile | null;
  latestXray?: XrayResult | null;
  onChanged?: () => void;
}) {
  const { t, locale } = useI18n();
  const ptext = (key: ProfileKey) => profileText(locale, key);
  const [profile, setProfile] = useState<LungProfile | null>(null);
  const [choice, setChoice] = useState<TbHistory | null>(null);
  const [message, setMessage] = useState<{ key: MessageKey; tone?: 'error' } | null>(null);
  const [editing, setEditing] = useState(false);
  const [saves, setSaves] = useState(0);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);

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

  const saveTb = async () => {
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
    onChanged?.();
  };

  /** Clear every profile answer (TB history back to "Not sure"); history and X-rays stay. */
  const resetProfile = async () => {
    setResetting(true);
    const [answers, tb] = await Promise.all([
      call(() =>
        setRespiratoryProfile({
          body: {
            conditions: [],
            smoking: 'unknown',
            smoke_exposure: [],
            triggers: [],
            inhalers: [],
            symptoms: [],
          },
        }),
      ),
      call(() => setLungProfile({ body: { tb_history: 'unknown' } })),
    ]);
    setResetting(false);
    setConfirmReset(false);
    if (!answers.ok || !tb.ok) {
      const code = !answers.ok ? answers.code : !tb.ok ? tb.code : 'generic';
      setMessage({ key: code === 'network' ? 'error.network' : 'error.generic', tone: 'error' });
      return;
    }
    setProfile(tb.data);
    setChoice(tb.data.tb_history);
    setMessage({ key: 'profile.resetDone' });
    setSaves((n) => n + 1);
    onChanged?.();
  };

  const finished = () => {
    setEditing(false);
    setSaves((n) => n + 1);
    onChanged?.();
  };

  const hasProfile = hasAnswers(respiratory);
  const canReset = hasProfile || (profile !== null && profile.tb_history !== 'unknown');
  const chips: string[] = hasProfile
    ? [
        ...respiratory.conditions.map((c) => ptext(`condition.${c}` as ProfileKey)),
        ptext(`smoking.${respiratory.smoking}` as ProfileKey),
        ...respiratory.smoke_exposure.map((e) => ptext(`exposure.${e}` as ProfileKey)),
        ...respiratory.inhalers.map((i) => ptext(`inhaler.${i}` as ProfileKey)),
      ]
    : [];
  const triggers = hasProfile
    ? respiratory.triggers.map((x) => ptext(`trigger.${x}` as ProfileKey))
    : [];
  const symptoms = hasProfile
    ? respiratory.symptoms.map((x) => ptext(`symptom.${x}` as ProfileKey))
    : [];

  return (
    <Screen onEmergency={onEmergency} scrollTopKey={saves}>
      <Title>{t('profile.title')}</Title>
      <LungHealthCard health={health} onCreateProfile={() => setEditing(true)} />

      {onAddXray || onMyXrays ? (
        <Card testID="xray-section">
          <View style={styles.head}>
            <Icon name="radiology-box-outline" size={22} color={colors.primary} />
            <Text style={styles.heading}>{xrayText(locale, 'myXrays') ?? ''}</Text>
          </View>
          {latestXray === null ? <Body tone="muted">{t('profile.noXray')}</Body> : null}
          {/* Full width, one under the other: the labels are long in every language. */}
          <View style={styles.buttons}>
            {onAddXray ? (
              <Button
                label={xrayText(locale, 'addXray') ?? ''}
                icon="camera-outline"
                compact
                onPress={onAddXray}
              />
            ) : null}
            {onMyXrays ? (
              <Button
                label={xrayText(locale, 'myXrays') ?? ''}
                variant="secondary"
                icon="image-multiple-outline"
                compact
                onPress={onMyXrays}
              />
            ) : null}
          </View>
        </Card>
      ) : null}
      {latestXray ? <XrayResultView result={latestXray} locale={locale} /> : null}

      {!editing ? (
        <Card testID="profile-overview">
          <View style={styles.head}>
            <Icon name="account-heart-outline" size={22} color={colors.primary} />
            <Text style={styles.heading}>{t('profile.overview')}</Text>
          </View>
          {profile ? (
            <View style={styles.line}>
              <Text style={styles.label}>{t('profile.tbQuestion')}</Text>
              <Badge
                tone={profile.tb_history === 'on_treatment' ? 'warning' : 'info'}
                label={t(`tb.${profile.tb_history}`)}
              />
            </View>
          ) : null}
          {hasProfile ? (
            <>
              <View style={styles.chips}>
                {chips.map((chip) => (
                  <View key={chip} style={styles.chip}>
                    <Text style={styles.chipText}>{chip}</Text>
                  </View>
                ))}
              </View>
              {triggers.length > 0 ? (
                <Body tone="muted">{`${ptext('section.triggers')} ${triggers.join(', ')}`}</Body>
              ) : null}
              {symptoms.length > 0 ? (
                <Body tone="muted">{`${ptext('section.symptoms')} ${symptoms.join(', ')}`}</Body>
              ) : null}
            </>
          ) : (
            <Body tone="muted">{summaryText(locale, 'createProfileHint')}</Body>
          )}
          <Button
            label={summaryText(locale, hasProfile ? 'updateProfile' : 'createProfile')}
            icon={hasProfile ? 'pencil-outline' : 'account-plus-outline'}
            variant={hasProfile ? 'secondary' : 'primary'}
            onPress={() => setEditing(true)}
          />
          {canReset && !confirmReset ? (
            <Button
              label={t('profile.reset')}
              variant="ghost"
              icon="restore"
              onPress={() => setConfirmReset(true)}
            />
          ) : null}
          {confirmReset ? (
            <View style={styles.confirm} testID="reset-confirm">
              <Body>{t('profile.resetConfirm')}</Body>
              <View style={styles.row}>
                <View style={styles.half}>
                  <Button
                    label={t('profile.resetYes')}
                    variant="emergency"
                    icon="restore"
                    compact
                    busy={resetting}
                    onPress={() => void resetProfile()}
                  />
                </View>
                <View style={styles.half}>
                  <Button
                    label={t('profile.resetCancel')}
                    variant="secondary"
                    compact
                    onPress={() => setConfirmReset(false)}
                  />
                </View>
              </View>
            </View>
          ) : null}
        </Card>
      ) : (
        <>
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
              onPress={() => void saveTb()}
              disabled={choice === null}
            />
          </Card>
          <RespiratoryProfileForm onSaved={finished} />
          <Button
            label={t('profile.close')}
            variant="ghost"
            icon="chevron-up"
            onPress={() => setEditing(false)}
          />
        </>
      )}
      {message ? <Body tone={message.tone}>{t(message.key)}</Body> : null}
      <Body tone="muted">{summaryText(locale, 'screeningNote')}</Body>
    </Screen>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  heading: { fontSize: type.body, fontWeight: '800', color: colors.text, flexShrink: 1 },
  row: { flexDirection: 'row', gap: spacing.sm },
  buttons: { gap: spacing.sm },
  confirm: {
    gap: spacing.sm,
    padding: spacing.md,
    borderRadius: 12,
    backgroundColor: colors.emergencySoft,
  },
  half: { flex: 1 },
  line: { gap: spacing.xs },
  label: { fontSize: type.small, color: colors.muted, fontWeight: '700' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  chip: {
    backgroundColor: colors.primarySoft,
    borderRadius: 999,
    paddingHorizontal: spacing.sm,
    paddingVertical: 4,
  },
  chipText: { color: colors.primary, fontWeight: '700', fontSize: type.small },
});
