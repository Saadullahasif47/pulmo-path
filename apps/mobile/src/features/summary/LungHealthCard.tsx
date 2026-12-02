import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useState } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';

import {
  Badge,
  Button,
  Card,
  Icon,
  type IconName,
  Loading,
  useReducedMotion,
} from '../../design-system/components';
import { colors, motion, radius, shadow, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { HealthLevel, LungHealth, Tone } from './lungHealth';
import { type SummaryKey, summaryText } from './summaryText';

const LEVEL_LOOK: Record<HealthLevel, { from: string; to: string; icon: IconName }> = {
  good: { from: '#17703F', to: '#1E8A52', icon: 'emoticon-happy-outline' },
  fair: { from: '#0A5961', to: '#0B6E77', icon: 'emoticon-neutral-outline' },
  watch: { from: '#8A5A00', to: '#B7791F', icon: 'alert-outline' },
  see_doctor: { from: '#A3301F', to: '#C23A2E', icon: 'doctor' },
  unknown: { from: '#4A5E66', to: '#5F757E', icon: 'help-circle-outline' },
};

const TONE_ICON: Record<Tone, IconName> = {
  danger: 'alert-circle',
  warning: 'alert',
  info: 'information',
  success: 'check-circle',
};
const TONE_COLOUR: Record<Tone, string> = {
  danger: colors.danger,
  warning: colors.warning,
  info: colors.primary,
  success: colors.success,
};

/**
 * The summary at the top of Home and My Lung Profile: a coloured status band with the score,
 * the reasons, the TB check and the air sensitivity. `compact` shows only the band and the
 * three most important reasons, with a button to the details.
 */
export function LungHealthCard({
  health,
  compact = false,
  onDetails,
  onCreateProfile,
}: {
  health: LungHealth | null;
  compact?: boolean;
  onDetails?: () => void;
  onCreateProfile?: () => void;
}) {
  const { locale } = useI18n();
  const text = (key: SummaryKey, values?: Record<string, string | number>) =>
    summaryText(locale, key, values);
  if (health === null) {
    return (
      <Card>
        <Loading label={text('title')} />
      </Card>
    );
  }
  const look = LEVEL_LOOK[health.level];
  const factors = compact ? health.factors.slice(0, 3) : health.factors;

  return (
    <View style={styles.wrap} testID="lung-health">
      <LinearGradient
        colors={[look.from, look.to]}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={styles.band}
      >
        <View style={styles.bandTop}>
          <View style={styles.bandText}>
            <Text style={styles.kicker}>{text('title')}</Text>
            <Text style={styles.level} testID={`level-${health.level}`}>
              {text(`level.${health.level}`)}
            </Text>
          </View>
          <View style={styles.iconBubble}>
            <Icon name={look.icon} size={30} color="#FFFFFF" />
          </View>
        </View>
        {health.score !== null ? (
          <View style={styles.scoreRow}>
            <Text style={styles.score} testID="health-score">
              {health.score}
            </Text>
            <Text style={styles.scoreOf}>/100</Text>
            <View style={styles.scoreBarWrap}>
              <Text style={styles.scoreLabel}>{text('scoreLabel')}</Text>
              <ScoreBar value={health.score} />
            </View>
          </View>
        ) : null}
        <Text style={styles.hint}>{text(`hint.${health.level}`)}</Text>
        {health.sources > 0 ? (
          <Text style={styles.sources}>{text('sources', { count: health.sources })}</Text>
        ) : null}
      </LinearGradient>

      {health.needsProfile && onCreateProfile ? (
        <Card style={styles.cta}>
          <Text style={styles.heading}>{text('createProfile')}</Text>
          <Text style={styles.body}>{text('createProfileHint')}</Text>
          <Button
            label={text('createProfile')}
            icon="account-plus-outline"
            onPress={onCreateProfile}
          />
        </Card>
      ) : null}

      {factors.length > 0 ? (
        <Card>
          <Text style={styles.heading}>{text('why')}</Text>
          {factors.map((factor) => (
            <View key={factor.key} style={styles.factor}>
              <Icon name={TONE_ICON[factor.tone]} size={20} color={TONE_COLOUR[factor.tone]} />
              <Text style={styles.factorText}>
                {text(`factor.${factor.key}`, { value: factor.value ?? '' })}
              </Text>
            </View>
          ))}
          {compact && onDetails ? (
            <Button
              label={text('openDetails')}
              variant="ghost"
              icon="chevron-right"
              compact
              onPress={onDetails}
            />
          ) : null}
        </Card>
      ) : null}

      {!compact ? (
        <View style={styles.pair}>
          <Card style={styles.half}>
            <View style={styles.cardHead}>
              <Icon name="bacteria-outline" size={22} color={colors.primary} />
              <Text style={styles.heading}>{text('tbTitle')}</Text>
            </View>
            <Badge
              tone={
                health.tb === 'none'
                  ? 'success'
                  : health.tb === 'on_treatment'
                    ? 'warning'
                    : 'danger'
              }
              label={text(`tb.${health.tb}`)}
            />
          </Card>
          <Card style={styles.half}>
            <View style={styles.cardHead}>
              <Icon name="weather-hazy" size={22} color={colors.primary} />
              <Text style={styles.heading}>{text('airTitle')}</Text>
            </View>
            <Badge
              tone={
                health.air === 'normal'
                  ? 'success'
                  : health.air === 'sensitive'
                    ? 'warning'
                    : 'danger'
              }
              label={text(`air.${health.air}`)}
            />
          </Card>
        </View>
      ) : null}
    </View>
  );
}

/** A bar that fills to the score once; green, amber or red by the score. */
function ScoreBar({ value }: { value: number }) {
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
  const width = fill.interpolate({ inputRange: [0, 100], outputRange: ['0%', '100%'] });
  return (
    <View style={styles.bar} accessibilityElementsHidden importantForAccessibility="no">
      <Animated.View style={[styles.barFill, { width }]} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.md },
  band: { borderRadius: radius.lg, padding: spacing.lg, gap: spacing.sm, ...shadow.raised },
  bandTop: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  bandText: { flex: 1, gap: 2 },
  kicker: { color: 'rgba(255,255,255,0.85)', fontSize: type.small, fontWeight: '700' },
  level: { color: '#FFFFFF', fontSize: type.title, fontWeight: '800' },
  iconBubble: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: 'rgba(255,255,255,0.18)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  scoreRow: { flexDirection: 'row', alignItems: 'flex-end', gap: spacing.xs },
  score: { color: '#FFFFFF', fontSize: 52, fontWeight: '800', lineHeight: 56 },
  scoreOf: {
    color: 'rgba(255,255,255,0.85)',
    fontSize: type.subtitle,
    fontWeight: '700',
    paddingBottom: 8,
  },
  scoreBarWrap: { flex: 1, gap: 4, paddingBottom: 10, paddingLeft: spacing.sm },
  scoreLabel: { color: 'rgba(255,255,255,0.85)', fontSize: type.caption, fontWeight: '700' },
  bar: {
    height: 10,
    borderRadius: 5,
    backgroundColor: 'rgba(255,255,255,0.25)',
    overflow: 'hidden',
  },
  barFill: { height: '100%', borderRadius: 5, backgroundColor: '#FFFFFF' },
  hint: { color: '#FFFFFF', fontSize: type.body, lineHeight: 24 },
  sources: { color: 'rgba(255,255,255,0.8)', fontSize: type.caption },
  cta: { borderWidth: 1.5, borderColor: colors.primary },
  heading: { fontSize: type.body, fontWeight: '800', color: colors.text, flexShrink: 1 },
  body: { fontSize: type.small, color: colors.muted, lineHeight: 22 },
  factor: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  factorText: { flex: 1, fontSize: type.small, color: colors.text, lineHeight: 22 },
  pair: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  half: { flexGrow: 1, flexBasis: 260 },
  cardHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
});
