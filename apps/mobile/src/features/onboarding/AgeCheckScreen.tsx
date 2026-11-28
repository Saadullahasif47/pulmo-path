import { useState } from 'react';
import { StyleSheet, Switch, Text, TextInput, View } from 'react-native';

import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, MIN_TOUCH, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { type AgeDecision, checkAge } from './age';
import { type AdultConfirmation, useOnboarding } from './OnboardingProvider';

const PROBLEM: Record<Exclude<AgeDecision, 'adult'>, MessageKey> = {
  under_18: 'age.under18',
  invalid_year: 'age.invalidYear',
  confirmation_needed: 'age.confirmationNeeded',
};

export function AgeCheckScreen({
  onAdult,
  onEmergency,
  currentYear = new Date().getFullYear(),
}: {
  onAdult: (adult: AdultConfirmation) => void;
  onEmergency: () => void;
  currentYear?: number;
}) {
  const { t } = useI18n();
  const { setAdult } = useOnboarding();
  const [birthYear, setBirthYear] = useState('');
  const [confirms, setConfirms] = useState(false);
  const [problem, setProblem] = useState<MessageKey | null>(null);

  const submit = () => {
    const decision = checkAge(birthYear, confirms, currentYear);
    if (decision !== 'adult') {
      setAdult(null); // a refused year is never kept (S23)
      setProblem(PROBLEM[decision]);
      return;
    }
    const adult = { birthYear: Number(birthYear.trim()), confirmsAdult: confirms };
    setAdult(adult);
    setProblem(null);
    onAdult(adult);
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('age.title')}</Title>
      <Body>{t('age.explanation')}</Body>
      <Text style={styles.label}>{t('age.birthYear')}</Text>
      <TextInput
        accessibilityLabel={t('age.birthYear')}
        inputMode="numeric"
        keyboardType="number-pad"
        maxLength={4}
        value={birthYear}
        onChangeText={setBirthYear}
        style={styles.input}
      />
      <View style={styles.row}>
        <Switch
          accessibilityLabel={t('age.confirmAdult')}
          value={confirms}
          onValueChange={setConfirms}
        />
        <Text style={styles.label}>{t('age.confirmAdult')}</Text>
      </View>
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
      <Button label={t('age.continue')} onPress={submit} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: type.body, color: colors.text, flexShrink: 1 },
  input: {
    minHeight: MIN_TOUCH,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    paddingHorizontal: spacing.md,
    fontSize: type.body,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
});
