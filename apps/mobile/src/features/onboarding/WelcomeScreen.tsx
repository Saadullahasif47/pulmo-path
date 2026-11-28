import { View } from 'react-native';

import { Body, Button, Screen, Title } from '../../design-system/components';
import { spacing } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import { LANGUAGE_NAMES, LOCALES } from '../../i18n/messages';

export function WelcomeScreen({
  onStart,
  onEmergency,
}: {
  onStart: () => void;
  onEmergency: () => void;
}) {
  const { t, locale, setLocale } = useI18n();
  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('language.title')}</Title>
      <View style={{ gap: spacing.sm }}>
        {LOCALES.map((option) => (
          <Button
            key={option}
            label={LANGUAGE_NAMES[option]}
            variant={option === locale ? 'primary' : 'secondary'}
            onPress={() => setLocale(option)}
          />
        ))}
      </View>
      <Body tone="muted">{t('age.explanation')}</Body>
      <Button label={t('welcome.start')} onPress={onStart} />
    </Screen>
  );
}
