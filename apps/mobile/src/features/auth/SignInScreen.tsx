import { useState } from 'react';
import { Platform, StyleSheet, Text, TextInput } from 'react-native';

import { call } from '../../api/errors';
import { requestOtp, signInWithOtp } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, MIN_TOUCH, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { useOnboarding } from '../onboarding/OnboardingProvider';
import { toE164Pakistan } from './phone';
import { useSession } from './SessionProvider';

// API error codes the person can act on; anything else is "something went wrong".
const ERRORS: Record<string, MessageKey> = {
  network: 'error.network',
  invalid_code: 'error.invalidCode',
  rate_limited: 'error.rateLimited',
  under_18: 'age.under18',
  adult_confirmation_needed: 'age.confirmationNeeded',
  account_unavailable: 'error.accountUnavailable',
  birth_year_required: 'error.birthYearRequired',
};

const DEVICE = {
  label: 'LungGuard app',
  platform: Platform.OS === 'ios' ? 'ios' : Platform.OS === 'web' ? 'web' : 'android',
} as const;

export function SignInScreen({
  onSignedIn,
  onNeedsAge,
  onEmergency,
}: {
  onSignedIn: () => void;
  onNeedsAge: () => void;
  onEmergency: () => void;
}) {
  const { t } = useI18n();
  const { adult } = useOnboarding();
  const { signedIn } = useSession();
  const [phoneText, setPhoneText] = useState('');
  const [phone, setPhone] = useState<string | null>(null); // set once a code was sent
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState<MessageKey | null>(null);
  const [busy, setBusy] = useState(false);

  const fail = (errorCode: string) => setProblem(ERRORS[errorCode] ?? 'error.generic');

  const sendCode = async () => {
    const e164 = toE164Pakistan(phoneText);
    if (e164 === null) {
      setProblem('error.invalidPhone');
      return;
    }
    setBusy(true);
    const result = await call(() => requestOtp({ body: { phone: e164 } }));
    setBusy(false);
    if (!result.ok) return fail(result.code);
    setProblem(null);
    setPhone(e164);
  };

  const verify = async () => {
    if (phone === null) return;
    setBusy(true);
    const result = await call(() =>
      signInWithOtp({
        body: {
          phone,
          code: code.trim(),
          device: DEVICE,
          birth_year: adult?.birthYear ?? null,
          confirms_adult: adult?.confirmsAdult ?? false,
        },
      }),
    );
    setBusy(false);
    if (!result.ok) {
      if (result.code === 'birth_year_required') return onNeedsAge();
      return fail(result.code);
    }
    await signedIn(result.data);
    onSignedIn();
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('signIn.title')}</Title>
      {phone === null ? (
        <>
          <Text style={styles.label}>{t('signIn.phone')}</Text>
          <TextInput
            accessibilityLabel={t('signIn.phone')}
            autoComplete="tel"
            inputMode="tel"
            keyboardType="phone-pad"
            value={phoneText}
            onChangeText={setPhoneText}
            style={styles.input}
          />
          <Body tone="muted">{t('signIn.phoneHint')}</Body>
          <Button label={t('signIn.sendCode')} onPress={() => void sendCode()} disabled={busy} />
        </>
      ) : (
        <>
          <Text style={styles.label}>{t('signIn.code')}</Text>
          <TextInput
            accessibilityLabel={t('signIn.code')}
            autoComplete="sms-otp"
            inputMode="numeric"
            keyboardType="number-pad"
            maxLength={6}
            textContentType="oneTimeCode"
            value={code}
            onChangeText={setCode}
            style={styles.input}
          />
          <Button label={t('signIn.verify')} onPress={() => void verify()} disabled={busy} />
          <Button
            label={t('signIn.otherNumber')}
            variant="secondary"
            onPress={() => {
              setPhone(null);
              setCode('');
              setProblem(null);
            }}
          />
        </>
      )}
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: type.body, color: colors.text },
  input: {
    minHeight: MIN_TOUCH,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    paddingHorizontal: spacing.md,
    fontSize: type.body,
  },
});
