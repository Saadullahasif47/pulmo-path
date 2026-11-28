import { Button, Screen, Title } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';

export type HomeTarget = 'planner' | 'profile' | 'peakFlow';

export function HomeScreen({
  onOpen,
  onEmergency,
  onSignOut,
}: {
  onOpen: (target: HomeTarget) => void;
  onEmergency: () => void;
  onSignOut: () => void;
}) {
  const { t } = useI18n();
  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('app.name')}</Title>
      <Button label={t('home.planner')} onPress={() => onOpen('planner')} />
      <Button label={t('home.profile')} onPress={() => onOpen('profile')} />
      <Button label={t('home.peakFlow')} onPress={() => onOpen('peakFlow')} />
      <Button label={t('planner.signOut')} variant="secondary" onPress={onSignOut} />
    </Screen>
  );
}
