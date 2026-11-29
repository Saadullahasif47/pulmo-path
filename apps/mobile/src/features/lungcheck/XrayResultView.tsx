import { StyleSheet, Text, View } from 'react-native';

import type { XrayResult } from '../../api/generated';
import { Body } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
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
    <View style={styles.card} testID="xray-result">
      {example ? (
        <View style={styles.banner} testID="example-banner">
          <Text style={styles.bannerText}>{text('exampleBanner')}</Text>
        </View>
      ) : null}
      <Text style={styles.decision}>{text(`decision.${result.decision_state}`)}</Text>
      <Body>{text(`next.${result.decision_state}`)}</Body>

      {result.decision_state === 'rejected-quality' && result.quality_reasons.length > 0 ? (
        <Body>
          {`${text('quality.reasons')} ${result.quality_reasons
            .map((reason) => xrayText(locale, `reason.${reason}`) ?? reason)
            .join(', ')}`}
        </Body>
      ) : null}

      {result.calibrated_score !== null ? (
        <Body>{text('score', { score: Math.round(result.calibrated_score * 100) })}</Body>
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
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
  },
  banner: { backgroundColor: colors.text, borderRadius: 6, padding: spacing.sm },
  bannerText: { color: colors.onPrimary, fontWeight: '700', fontSize: type.body },
  decision: { fontSize: type.body + 2, fontWeight: '700', color: colors.text },
  heading: { fontSize: type.body, fontWeight: '600', color: colors.text },
  zones: { gap: spacing.xs, marginTop: spacing.sm },
  lungHeader: { flexDirection: 'row', gap: spacing.sm },
  lungName: { flex: 1, textAlign: 'center', fontWeight: '600', color: colors.text },
  row: { flexDirection: 'row', gap: spacing.sm },
  zone: {
    flex: 1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 6,
    paddingVertical: spacing.md,
    alignItems: 'center',
  },
  zoneInvolved: { backgroundColor: colors.text, borderColor: colors.text },
  zoneText: { color: colors.text },
  zoneTextInvolved: { color: colors.onPrimary, fontWeight: '700' },
});
