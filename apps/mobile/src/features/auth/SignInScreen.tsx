import { useState } from 'react';
import { Platform, StyleSheet, View } from 'react-native';

import { call } from '../../api/errors';
import { register, requestOtp, signInWithOtp, signInWithPassword } from '../../api/generated';
import { Body, Button, Card, Field, Pill, Screen, Title } from '../../design-system/components';
import { spacing } from '../../design-system/tokens';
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
  invalid_credentials: 'error.invalidCredentials',
  email_taken: 'error.emailTaken',
  validation_error: 'error.invalidEmail', // the password length is checked before sending
};

const DEVICE = {
  label: 'Pulmo Path app',
  platform: Platform.OS === 'ios' ? 'ios' : Platform.OS === 'web' ? 'web' : 'android',
} as const;

export const MIN_PASSWORD = 10; // the server's own minimum (PasswordRegistration)
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export type AuthTab = 'signin' | 'signup';

/**
 * Sign in or create an account with email (the username) and password; or, one tap away, with a
 * mobile number and an SMS code. Creating an account needs the age step first (adults only).
 */
export function SignInScreen({
  onSignedIn,
  onNeedsAge,
  onEmergency,
  initialTab = 'signin',
  startWith = 'email',
}: {
  onSignedIn: () => void;
  onNeedsAge: () => void;
  onEmergency: () => void;
  initialTab?: AuthTab;
  startWith?: 'email' | 'phone';
}) {
  const { t } = useI18n();
  const { adult } = useOnboarding();
  const { signedIn } = useSession();
  const [method, setMethod] = useState<'email' | 'phone'>(startWith);
  const [tab, setTab] = useState<AuthTab>(initialTab);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [phoneText, setPhoneText] = useState('');
  const [phone, setPhone] = useState<string | null>(null); // set once a code was sent
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState<MessageKey | null>(null);
  const [busy, setBusy] = useState(false);

  const fail = (errorCode: string) => setProblem(ERRORS[errorCode] ?? 'error.generic');

  const finish = async (tokens: Parameters<typeof signedIn>[0]) => {
    await signedIn(tokens);
    onSignedIn();
  };

  // Email and password ------------------------------------------------------------------------
  const submitEmail = async () => {
    const address = email.trim().toLowerCase();
    if (!EMAIL.test(address)) return setProblem('error.invalidEmail');
    if (tab === 'signup') {
      if (password.length < MIN_PASSWORD) return setProblem('error.passwordShort');
      if (password !== confirm) return setProblem('error.passwordMismatch');
      if (adult === null) return onNeedsAge();
    } else if (password.length === 0) {
      return setProblem('error.invalidCredentials');
    }
    setBusy(true);
    const result =
      tab === 'signup'
        ? await call(() =>
            register({
              body: {
                email: address,
                password,
                device: DEVICE,
                birth_year: adult?.birthYear ?? null,
                confirms_adult: adult?.confirmsAdult ?? false,
              },
            }),
          )
        : await call(() =>
            signInWithPassword({ body: { email: address, password, device: DEVICE } }),
          );
    setBusy(false);
    if (!result.ok) {
      if (result.code === 'birth_year_required') return onNeedsAge();
      return fail(result.code);
    }
    setProblem(null);
    await finish(result.data);
  };

  // Mobile number and SMS code (unchanged) ----------------------------------------------------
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
    await finish(result.data);
  };

  const switchMethod = (next: 'email' | 'phone') => {
    setMethod(next);
    setProblem(null);
  };

  if (method === 'phone') {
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
        <Button
          label={t('auth.useEmail')}
          variant="ghost"
          icon="email-outline"
          onPress={() => switchMethod('email')}
        />
      </Screen>
    );
  }

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t(tab === 'signup' ? 'auth.titleSignUp' : 'auth.titleSignIn')}</Title>
      <View style={styles.tabs}>
        <Pill
          label={t('auth.tabSignIn')}
          selected={tab === 'signin'}
          onPress={() => {
            setTab('signin');
            setProblem(null);
          }}
        />
        <Pill
          label={t('auth.tabSignUp')}
          selected={tab === 'signup'}
          onPress={() => {
            setTab('signup');
            setProblem(null);
          }}
        />
      </View>
      <Card>
        <Field
          label={t('auth.email')}
          autoComplete="email"
          autoCapitalize="none"
          autoCorrect={false}
          inputMode="email"
          keyboardType="email-address"
          textContentType="username"
          placeholder="name@gmail.com"
          value={email}
          onChangeText={setEmail}
        />
        <Field
          label={t('auth.password')}
          hint={tab === 'signup' ? t('auth.passwordHint') : undefined}
          autoComplete={tab === 'signup' ? 'new-password' : 'current-password'}
          autoCapitalize="none"
          autoCorrect={false}
          secureTextEntry={!showPassword}
          textContentType={tab === 'signup' ? 'newPassword' : 'password'}
          value={password}
          onChangeText={setPassword}
        />
        {tab === 'signup' ? (
          <Field
            label={t('auth.confirmPassword')}
            autoComplete="new-password"
            autoCapitalize="none"
            autoCorrect={false}
            secureTextEntry={!showPassword}
            textContentType="newPassword"
            value={confirm}
            onChangeText={setConfirm}
          />
        ) : null}
        <Button
          label={t(showPassword ? 'auth.hidePassword' : 'auth.showPassword')}
          variant="ghost"
          compact
          icon={showPassword ? 'eye-off-outline' : 'eye-outline'}
          onPress={() => setShowPassword((shown) => !shown)}
        />
        <Button
          label={t(tab === 'signup' ? 'auth.createAccount' : 'auth.signIn')}
          icon={tab === 'signup' ? 'account-plus-outline' : 'login'}
          onPress={() => void submitEmail()}
          busy={busy}
        />
      </Card>
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
      <Button
        label={t('auth.usePhone')}
        variant="ghost"
        icon="cellphone"
        onPress={() => switchMethod('phone')}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  code: { fontSize: 24, letterSpacing: 8, textAlign: 'center', fontWeight: '700' },
  tabs: { flexDirection: 'row', gap: spacing.sm },
});
