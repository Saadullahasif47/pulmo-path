import { useState } from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';

import { Body, Button, Card, Field, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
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
      <Body tone="muted">{t('age.explanation')}</Body>
      <Card>
        <Field
          label={t('age.birthYear')}
          inputMode="numeric"
          keyboardType="number-pad"
          maxLength={4}
          placeholder="1990"
          value={birthYear}
          onChangeText={setBirthYear}
        />
        <View style={styles.row}>
          <Switch
            accessibilityLabel={t('age.confirmAdult')}
            value={confirms}
            onValueChange={setConfirms}
            trackColor={{ true: colors.primary, false: colors.border }}
            thumbColor={colors.surface}
          />
          <Text style={styles.label}>{t('age.confirmAdult')}</Text>
        </View>
      </Card>
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
      <Button label={t('age.continue')} icon="arrow-right" onPress={submit} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: type.body, color: colors.text, flexShrink: 1 },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingTop: spacing.sm },
});
