import * as Linking from 'expo-linking';
import { useState } from 'react';

import { Body, Button, Screen, Title } from '../../design-system/components';
import { useI18n } from '../../i18n/I18nProvider';

// Punjab Emergency Service (Rescue 1122), named in the plan (Sections 5.2 item 4 and 12).
export const RESCUE_NUMBER = '1122';

/**
 * The emergency screen works with no network and no sign-in (Section 12, S1a, S1b, S34). Its
 * guidance text is the clinician-signed TPL-EMERGENCY template; until gate G2 only the call
 * button and a pending notice are shown, never invented wording.
 */
export function EmergencyScreen() {
  const { t } = useI18n();
  const [callUnavailable, setCallUnavailable] = useState(false);

  const call = async () => {
    const url = `tel:${RESCUE_NUMBER}`;
    try {
      if (!(await Linking.canOpenURL(url))) {
        setCallUnavailable(true);
        return;
      }
      await Linking.openURL(url);
    } catch {
      setCallUnavailable(true);
    }
  };

  return (
    <Screen>
      <Title>{t('emergency.title')}</Title>
      <Button label={t('emergency.call')} variant="emergency" onPress={() => void call()} />
      {callUnavailable ? <Body tone="error">{t('emergency.callUnavailable')}</Body> : null}
      <Body tone="muted">{t('emergency.pendingTemplate')}</Body>
    </Screen>
  );
}
