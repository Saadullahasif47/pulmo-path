import { Body, Button, Screen, Title } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';

/**
 * The Research Lab shell (Section 10.5): sandbox only, clearly labelled, separate from advice.
 * Lung Check opens only when the server enables it (TB_FEATURE_ENABLED in a sandbox; S48).
 */
export function ResearchLabScreen({
  lungCheckAvailable,
  onOpenLungCheck,
  onEmergency,
}: {
  lungCheckAvailable: boolean;
  onOpenLungCheck: () => void;
  onEmergency: () => void;
}) {
  const { t } = useI18n();
  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('research.title')}</Title>
      <Body tone="error">{t('research.notice')}</Body>
      <Button
        label={t('research.lungCheck')}
        onPress={onOpenLungCheck}
        disabled={!lungCheckAvailable}
      />
      {lungCheckAvailable ? null : <Body tone="muted">{t('research.lungCheckUnavailable')}</Body>}
    </Screen>
  );
}
