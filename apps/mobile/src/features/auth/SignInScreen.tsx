import { useState } from 'react';
import { Platform, StyleSheet } from 'react-native';

import { call } from '../../api/errors';
import { requestOtp, signInWithOtp } from '../../api/generated';
import { Body, Button, Card, Field, Screen, Title } from '../../design-system/components';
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
  label: 'Pulmo Path app',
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
      <Card>
        {phone === null ? (
          <>
            <Field
              label={t('signIn.phone')}
              hint={t('signIn.phoneHint')}
              autoComplete="tel"
              inputMode="tel"
              keyboardType="phone-pad"
              placeholder="03XX XXXXXXX"
              value={phoneText}
              onChangeText={setPhoneText}
            />
            <Button
              label={t('signIn.sendCode')}
              icon="message-text-outline"
              onPress={() => void sendCode()}
              busy={busy}
            />
          </>
        ) : (
          <>
            <Field
              label={t('signIn.code')}
              autoComplete="sms-otp"
              inputMode="numeric"
              keyboardType="number-pad"
              maxLength={6}
              textContentType="oneTimeCode"
              placeholder="••••••"
              value={code}
              onChangeText={setCode}
              style={styles.code}
            />
            <Button
              label={t('signIn.verify')}
              icon="shield-check-outline"
              onPress={() => void verify()}
              busy={busy}
            />
            <Button
              label={t('signIn.otherNumber')}
              variant="ghost"
              onPress={() => {
                setPhone(null);
                setCode('');
                setProblem(null);
              }}
            />
          </>
        )}
      </Card>
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  code: { fontSize: 24, letterSpacing: 8, textAlign: 'center', fontWeight: '700' },
});
