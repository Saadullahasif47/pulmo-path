import { Body, Button, Screen, Title } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';

/**
 * The Research Lab shell (Section 10.5): sandbox only, clearly labelled, separate from advice.
 * Lung Check stays listed but closed until its capture-and-upload pipeline and the released
 * research model exist (ML-4); the screen opens no route before then.
 */
export function ResearchLabScreen({ onEmergency }: { onEmergency: () => void }) {
  const { t } = useI18n();
  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('research.title')}</Title>
      <Body tone="error">{t('research.notice')}</Body>
      <Button label={t('research.lungCheck')} onPress={() => undefined} disabled />
      <Body tone="muted">{t('research.lungCheckUnavailable')}</Body>
    </Screen>
  );
}
