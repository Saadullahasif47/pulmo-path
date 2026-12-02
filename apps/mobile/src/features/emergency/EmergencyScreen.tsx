import * as Linking from 'expo-linking';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Body, Button, Card, Icon, Pulse, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';

// Punjab Emergency Service (Rescue 1122), named in the plan (Sections 5.2 item 4 and 12).
export const RESCUE_NUMBER = '1122';
const STEPS = ['emergency.step1', 'emergency.step2', 'emergency.step3', 'emergency.step4'] as const;

/**
 * The emergency screen works with no network and no sign-in (Section 12, S1a, S1b, S34): the call
 * button first, then general first-aid steps for breathing trouble that every public first-aid
 * guide gives (when to call, sit upright, reliever if prescribed, fresh air, do not stay alone).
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
      <Card testID="emergency-when">
        <View style={styles.head}>
          <Icon name="alert-octagon" size={22} color={colors.danger} />
          <Text style={styles.heading}>{t('emergency.whenTitle')}</Text>
        </View>
        <Body>{t('emergency.when')}</Body>
      </Card>
      <Card>
        <View style={styles.head}>
          <Icon name="hand-heart-outline" size={22} color={colors.primary} />
          <Text style={styles.heading}>{t('emergency.whileTitle')}</Text>
        </View>
        {STEPS.map((step, index) => (
          <View key={step} style={styles.step}>
            <View style={styles.stepNumber}>
              <Text style={styles.stepNumberText}>{index + 1}</Text>
            </View>
            <Text style={styles.stepText}>{t(step)}</Text>
          </View>
        ))}
      </Card>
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
  head: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  heading: { fontSize: type.body, fontWeight: '800', color: colors.text },
  step: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.sm },
  stepNumber: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepNumberText: { color: colors.primary, fontWeight: '800' },
  stepText: { flex: 1, fontSize: type.body, color: colors.text, lineHeight: 24 },
});
