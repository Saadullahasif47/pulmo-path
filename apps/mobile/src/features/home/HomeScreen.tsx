import { Button, Screen, Title } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';

export type HomeTarget = 'planner' | 'profile' | 'peakFlow' | 'researchLab';

export function HomeScreen({
  onOpen,
  onEmergency,
  onSignOut,
  researchLab = false,
}: {
  researchLab?: boolean;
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
      {researchLab ? (
        <Button
          label={t('home.researchLab')}
          variant="secondary"
          onPress={() => onOpen('researchLab')}
        />
      ) : null}
      <Button label={t('planner.signOut')} variant="secondary" onPress={onSignOut} />
    </Screen>
  );
}
