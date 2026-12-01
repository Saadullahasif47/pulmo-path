import * as Linking from 'expo-linking';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Body, Button, Card, Icon, Pulse, Screen, Title } from '../../design-system/components';
import { colors, spacing } from '../../design-system/tokens';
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
      <Card style={styles.card}>
        <Pulse>
          <View style={styles.circle}>
            <Icon name="phone" size={44} color={colors.onEmergency} />
          </View>
        </Pulse>
        <Text style={styles.number} accessibilityElementsHidden importantForAccessibility="no">
          {RESCUE_NUMBER}
        </Text>
        <View style={styles.full}>
          <Button
            label={t('emergency.call')}
            variant="emergency"
            icon="phone-outgoing"
            onPress={() => void call()}
          />
        </View>
      </Card>
      {callUnavailable ? <Body tone="error">{t('emergency.callUnavailable')}</Body> : null}
      <Body tone="muted">{t('emergency.pendingTemplate')}</Body>
    </Screen>
  );
}

const styles = StyleSheet.create({
  card: { alignItems: 'center', paddingVertical: spacing.xl, gap: spacing.lg },
  circle: {
    width: 104,
    height: 104,
    borderRadius: 52,
    backgroundColor: colors.emergency,
    alignItems: 'center',
    justifyContent: 'center',
  },
  number: { fontSize: 44, fontWeight: '800', color: colors.danger, letterSpacing: 4 },
  full: { alignSelf: 'stretch' },
});
