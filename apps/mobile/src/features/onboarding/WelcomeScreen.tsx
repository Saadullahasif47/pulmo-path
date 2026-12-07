import { View } from 'react-native';

import {
  Button,
  Card,
  Choice,
  FadeIn,
  Hero,
  Screen,
  Subtitle,
} from '../../design-system/components';
import { isSandboxBuild } from '../../api/config';
import { motion, spacing } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import { LANGUAGE_NAMES, LOCALES } from '../../i18n/messages';
import { ServerAddressCard } from './ServerAddressCard';

export function WelcomeScreen({
  onStart,
  onEmergency,
  onHaveAccount,
  demoServer = isSandboxBuild(),
}: {
  onStart: () => void;
  onEmergency: () => void;
  onHaveAccount?: () => void;
  demoServer?: boolean;
}) {
  const { t, locale, setLocale } = useI18n();
  return (
    <Screen onEmergency={onEmergency}>
      <Hero title={t('app.name')} subtitle={t('age.explanation')} icon="lungs" />
      <FadeIn delay={motion.stagger}>
        <Card>
          <Subtitle>{t('language.title')}</Subtitle>
          <View style={{ gap: spacing.sm }}>
            {LOCALES.map((option) => (
              <Choice
                key={option}
                label={LANGUAGE_NAMES[option]}
                selected={option === locale}
                onPress={() => setLocale(option)}
              />
            ))}
          </View>
        </Card>
      </FadeIn>
      <FadeIn delay={motion.stagger * 2}>
        <View style={{ gap: spacing.sm }}>
          <Button label={t('welcome.start')} icon="arrow-right" onPress={onStart} />
          {onHaveAccount ? (
            <Button
              label={t('auth.haveAccount')}
              variant="secondary"
              icon="login"
              onPress={onHaveAccount}
            />
          ) : null}
        </View>
      </FadeIn>
      {demoServer ? <ServerAddressCard /> : null}
    </Screen>
  );
}
