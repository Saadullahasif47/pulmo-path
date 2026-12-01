import { useEffect, useState } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';

import type { XrayResult } from '../../api/generated';
import { Body, Card, Icon, type IconName, useReducedMotion } from '../../design-system/components';
import { colors, motion, radius, spacing, type } from '../../design-system/tokens';
import type { Locale } from '../../i18n/messages';
import { xrayText } from './xrayText';

// The output contract's cut-off (xray.contract.ZONE_INVOLVED_AT, protocol Amendment 1).
export const ZONE_INVOLVED_AT = 0.5;
type Zone = 'RU' | 'RM' | 'RL' | 'LU' | 'LM' | 'LL';
// Radiological convention: the patient's right lung is on the left of the picture.
const ROWS: [Zone, Zone][] = [
  ['RU', 'LU'],
  ['RM', 'LM'],
  ['RL', 'LL'],
];

/**
 * One Lung Check result in the output contract's terms (research only, never a diagnosis): the
 * decision, what to do next, the research score, the six-zone map, and quality reasons when the
 * gate rejected the photo.
 */
export function XrayResultView({
  result,
  locale,
  example = false,
}: {
  result: XrayResult;
  locale: Locale;
  example?: boolean;
}) {
  const text = (key: string, values?: Record<string, string | number>) =>
    xrayText(locale, key, values) ?? '';
  const zones = result.zone_probabilities ?? null;
  const involved = (zone: Zone) => (zones ? (zones[zone] ?? 0) >= ZONE_INVOLVED_AT : false);
  return (
    <Card testID="xray-result">
      {example ? (
        <View style={styles.banner} testID="example-banner">
          <Icon name="eye-outline" size={18} color={colors.onPrimary} />
          <Text style={styles.bannerText}>{text('exampleBanner')}</Text>
        </View>
      ) : null}
      <View style={styles.decisionRow}>
        <View
          style={[styles.decisionIcon, { backgroundColor: DECISION[result.decision_state].bg }]}
        >
          <Icon
            name={DECISION[result.decision_state].icon}
            size={26}
            color={DECISION[result.decision_state].fg}
          />
        </View>
        <Text style={styles.decision}>{text(`decision.${result.decision_state}`)}</Text>
      </View>
      <Body>{text(`next.${result.decision_state}`)}</Body>

      {result.decision_state === 'rejected-quality' && result.quality_reasons.length > 0 ? (
        <Body>
          {`${text('quality.reasons')} ${result.quality_reasons
            .map((reason) => xrayText(locale, `reason.${reason}`) ?? reason)
            .join(', ')}`}
        </Body>
      ) : null}

      {result.calibrated_score !== null ? (
        <View style={styles.score}>
          <Body>{text('score', { score: Math.round(result.calibrated_score * 100) })}</Body>
          <Meter value={result.calibrated_score} />
        </View>
      ) : null}

      {zones ? (
        <View style={styles.zones}>
          <Text style={styles.heading}>{text('zones.title')}</Text>
          {result.involved_zone_count !== null ? (
            <Body>{text('zones.count', { count: result.involved_zone_count })}</Body>
          ) : null}
          <View style={styles.lungHeader}>
            <Text style={styles.lungName}>{text('zones.patientRight')}</Text>
            <Text style={styles.lungName}>{text('zones.patientLeft')}</Text>
          </View>
          {ROWS.map((row) => (
            <View key={row.join('-')} style={styles.row}>
              {row.map((zone) => (
                <View
                  key={zone}
                  testID={`zone-${zone}${involved(zone) ? '-involved' : ''}`}
                  style={[styles.zone, involved(zone) ? styles.zoneInvolved : null]}
                >
                  <Text style={involved(zone) ? styles.zoneTextInvolved : styles.zoneText}>
                    {text(`zone.${zone}`)}
                  </Text>
                </View>
              ))}
            </View>
          ))}
          <Body tone="muted">{text('zones.legend')}</Body>
        </View>
      ) : null}

      <Body tone="muted">{text('notDiagnosis')}</Body>
      <Body tone="muted">{text('model', { version: result.model_version })}</Body>
    </Card>
  );
}

type Decision = XrayResult['decision_state'];
const DECISION: Record<Decision, { icon: IconName; bg: string; fg: string }> = {
  'screen-positive-research': {
    icon: 'alert-circle-outline',
    bg: colors.emergencySoft,
    fg: colors.danger,
  },
  'screen-negative-research': {
    icon: 'check-circle-outline',
    bg: colors.successSoft,
    fg: colors.success,
  },
  abstain: { icon: 'help-circle-outline', bg: colors.warningSoft, fg: colors.warning },
  'rejected-quality': { icon: 'image-broken-variant', bg: colors.surfaceMuted, fg: colors.muted },
};

/** The research score as a bar that fills to its value once, on first view. */
function Meter({ value }: { value: number }) {
  const reduced = useReducedMotion();
  const fill = useState(() => new Animated.Value(reduced ? value : 0))[0];
  useEffect(() => {
    Animated.timing(fill, {
      toValue: value,
      duration: motion.slow * 2,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: false, // width cannot use the native driver
    }).start();
  }, [fill, value]);
  const width = fill.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] });
  return (
    <View style={styles.meter} accessibilityElementsHidden importantForAccessibility="no">
      <Animated.View style={[styles.meterFill, { width }]} />
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    backgroundColor: colors.text,
    borderRadius: radius.sm,
    padding: spacing.sm,
  },
  bannerText: { flex: 1, color: colors.onPrimary, fontWeight: '700', fontSize: type.small },
  decisionRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  decisionIcon: {
    width: 48,
    height: 48,
    borderRadius: 24,
    alignItems: 'center',
    justifyContent: 'center',
  },
  decision: { flex: 1, fontSize: type.subtitle - 2, fontWeight: '800', color: colors.text },
  score: { gap: spacing.xs },
  meter: {
    height: 10,
    borderRadius: 5,
    backgroundColor: colors.surfaceMuted,
    overflow: 'hidden',
  },
  meterFill: { height: '100%', borderRadius: 5, backgroundColor: colors.primary },
  heading: { fontSize: type.body, fontWeight: '700', color: colors.text },
  zones: { gap: spacing.sm, marginTop: spacing.sm },
  lungHeader: { flexDirection: 'row', gap: spacing.sm },
  lungName: { flex: 1, textAlign: 'center', fontWeight: '700', color: colors.muted },
  row: { flexDirection: 'row', gap: spacing.sm },
  zone: {
    flex: 1,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.primarySoft,
    borderRadius: radius.md,
    paddingVertical: spacing.md,
    alignItems: 'center',
  },
  zoneInvolved: { backgroundColor: colors.emergency, borderColor: colors.emergency },
  zoneText: { color: colors.primary, fontWeight: '600' },
  zoneTextInvolved: { color: colors.onPrimary, fontWeight: '800' },
});
