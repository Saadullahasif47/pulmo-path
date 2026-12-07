import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import {
  useEffect,
  useRef,
  useState,
  type ComponentProps,
  type ComponentRef,
  type ReactNode,
} from 'react';
import {
  AccessibilityInfo,
  ActivityIndicator,
  Animated,
  Easing,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useI18n } from '../i18n/I18nProvider';
import type { Locale } from '../i18n/messages';
import { colors, gradients, MIN_TOUCH, motion, radius, shadow, spacing, type } from './tokens';

export type IconName = ComponentProps<typeof MaterialCommunityIcons>['name'];

export function Icon({
  name,
  size = 22,
  color = colors.text,
}: {
  name: IconName;
  size?: number;
  color?: string;
}) {
  return (
    <MaterialCommunityIcons
      name={name}
      size={size}
      color={color}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}

/** True when the person asked the system for less motion; animations then show final states. */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    let alive = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then((value) => alive && setReduced(value))
      .catch(() => undefined);
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => {
      alive = false;
      subscription?.remove();
    };
  }, []);
  return reduced;
}

function tap(kind: 'light' | 'heavy' = 'light') {
  try {
    const style =
      kind === 'heavy' ? Haptics.ImpactFeedbackStyle.Heavy : Haptics.ImpactFeedbackStyle.Light;
    void Haptics.impactAsync(style).catch(() => undefined);
  } catch {
    // no haptics on this device: the tap still works
  }
}

/** Fades and lifts its children in once, after ``delay`` ms (a list staggers by index). */
export function FadeIn({
  children,
  delay = 0,
  style,
}: {
  children: ReactNode;
  delay?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const reduced = useReducedMotion();
  const progress = useState(() => new Animated.Value(0))[0];
  useEffect(() => {
    const animation = Animated.timing(progress, {
      toValue: 1,
      duration: motion.slow,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    });
    animation.start();
    return () => animation.stop();
  }, [delay, progress]);
  if (reduced) return <View style={style}>{children}</View>;
  const translateY = progress.interpolate({ inputRange: [0, 1], outputRange: [14, 0] });
  return (
    <Animated.View style={[style, { opacity: progress, transform: [{ translateY }] }]}>
      {children}
    </Animated.View>
  );
}

/** A pressable that sinks slightly under the finger and gives a light haptic tick. */
function PressScale({
  children,
  onPress,
  disabled,
  style,
  accessibilityLabel,
  accessibilityHint,
  haptic = 'light',
  selected,
}: {
  children: ReactNode;
  onPress: () => void;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
  accessibilityLabel: string;
  accessibilityHint?: string;
  haptic?: 'light' | 'heavy';
  selected?: boolean;
}) {
  const scale = useState(() => new Animated.Value(1))[0];
  const to = (value: number) =>
    Animated.spring(scale, {
      toValue: value,
      useNativeDriver: true,
      speed: 40,
      bounciness: 6,
    }).start();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: !!disabled, selected }}
      disabled={disabled}
      onPressIn={() => to(0.97)}
      onPressOut={() => to(1)}
      onPress={() => {
        tap(haptic);
        onPress();
      }}
    >
      <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>
    </Pressable>
  );
}

type ButtonProps = {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary' | 'emergency' | 'ghost';
  disabled?: boolean;
  busy?: boolean;
  icon?: IconName;
  compact?: boolean;
};

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled = false,
  busy = false,
  icon,
  compact = false,
}: ButtonProps) {
  const filled = variant === 'primary' || variant === 'emergency';
  const foreground = filled ? colors.onPrimary : colors.primary;
  const inner = (
    <View style={[styles.buttonInner, compact && styles.compact]}>
      {busy ? (
        <ActivityIndicator color={foreground} />
      ) : icon ? (
        <Icon name={icon} size={20} color={foreground} />
      ) : null}
      <Text style={[styles.buttonText, { color: foreground }]} numberOfLines={2}>
        {label}
      </Text>
    </View>
  );
  return (
    <PressScale
      accessibilityLabel={label}
      disabled={disabled || busy}
      onPress={onPress}
      haptic={variant === 'emergency' ? 'heavy' : 'light'}
      style={[
        styles.button,
        styles[variant],
        filled && shadow.raised,
        (disabled || busy) && styles.disabled,
      ]}
    >
      {filled ? (
        <LinearGradient
          colors={variant === 'emergency' ? gradients.emergency : gradients.brand}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={styles.gradientFill}
        >
          {inner}
        </LinearGradient>
      ) : (
        inner
      )}
    </PressScale>
  );
}

/** A choice among several (language, answers): a pill that shows when it is chosen. */
export function Choice({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  return (
    <PressScale
      accessibilityLabel={label}
      selected={selected}
      onPress={onPress}
      style={[styles.choice, selected && styles.choiceSelected]}
    >
      <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{label}</Text>
      <Icon
        name={selected ? 'check-circle' : 'checkbox-blank-circle-outline'}
        color={selected ? colors.primary : colors.border}
      />
    </PressScale>
  );
}

/** A small answer chip; several sit in a row (symptom levels, yes / no). */
export function Pill({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  return (
    <PressScale
      accessibilityLabel={label}
      selected={selected}
      onPress={onPress}
      style={[styles.pill, selected && styles.pillSelected]}
    >
      <Text style={[styles.pillText, selected && styles.pillTextSelected]}>{label}</Text>
    </PressScale>
  );
}

/** A round icon button (steppers, small actions); the label is read out, not shown. */
export function IconButton({
  icon,
  label,
  onPress,
}: {
  icon: IconName;
  label: string;
  onPress: () => void;
}) {
  return (
    <PressScale accessibilityLabel={label} onPress={onPress} style={styles.iconButton}>
      <Icon name={icon} size={24} color={colors.primary} />
    </PressScale>
  );
}

/**
 * Every screen: the brand bar and the always-visible emergency entry (works offline, Section 12).
 * Content fades in and is centred with a readable width on tablets. Changing `scrollTopKey`
 * scrolls back to the top (for example after saving, so the new result is in view).
 */
export function Screen({
  children,
  onEmergency,
  scrollTopKey,
}: {
  children: ReactNode;
  onEmergency?: () => void;
  scrollTopKey?: string | number;
}) {
  const { rtl, t } = useI18n();
  const scroller = useRef<ComponentRef<typeof ScrollView>>(null);
  useEffect(() => {
    if (scrollTopKey !== undefined) scroller.current?.scrollTo({ y: 0, animated: true });
  }, [scrollTopKey]);
  return (
    <SafeAreaView style={[styles.safe, { direction: rtl ? 'rtl' : 'ltr' }]}>
      <View style={styles.header}>
        <View style={styles.brand}>
          <LinearGradient
            colors={gradients.brand}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={styles.logo}
          >
            <Icon name="lungs" size={20} color={colors.onPrimary} />
          </LinearGradient>
          <Text accessibilityRole="header" style={styles.appName}>
            {t('app.name')}
          </Text>
        </View>
        <View style={styles.headerActions}>
          <LanguageButton />
          {onEmergency ? (
            <PressScale
              accessibilityLabel={t('emergency.open')}
              onPress={onEmergency}
              haptic="heavy"
              style={styles.sos}
            >
              <Icon name="phone-alert" size={18} color={colors.onEmergency} />
              <Text style={styles.sosText}>{t('emergency.open')}</Text>
            </PressScale>
          ) : null}
        </View>
      </View>
      <ScrollView
        ref={scroller}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <FadeIn style={styles.stack}>{children}</FadeIn>
      </ScrollView>
    </SafeAreaView>
  );
}

const NEXT_LANGUAGE: Record<Locale, Locale> = {
  'en-PK': 'ur-PK',
  'ur-PK': 'ur-Latn-PK',
  'ur-Latn-PK': 'en-PK',
};
const LANGUAGE_SHORT: Record<Locale, string> = {
  'en-PK': 'EN',
  'ur-PK': 'اردو',
  'ur-Latn-PK': 'Roman',
};

/** The language switch in the top bar: shows the current language, a tap moves to the next. */
export function LanguageButton() {
  const { t, locale, setLocale } = useI18n();
  return (
    <PressScale
      accessibilityLabel={t('language.change')}
      onPress={() => setLocale(NEXT_LANGUAGE[locale])}
      style={styles.language}
    >
      <Icon name="translate" size={16} color={colors.primary} />
      <Text style={styles.languageText}>{LANGUAGE_SHORT[locale]}</Text>
    </PressScale>
  );
}

/** A whole screen that waits (for example while the server says which features are on). */
export function WaitingScreen() {
  const { t } = useI18n();
  return (
    <Screen>
      <Loading label={t('common.loading')} />
    </Screen>
  );
}

export function Notice({
  children,
  icon = 'information-outline',
  tone = 'warning',
}: {
  children: string;
  icon?: IconName;
  tone?: 'warning' | 'info' | 'success' | 'danger';
}) {
  const palette = NOTICE[tone];
  return (
    <View style={[styles.notice, { backgroundColor: palette.bg }]}>
      <Icon name={icon} size={18} color={palette.fg} />
      <Text style={[styles.noticeText, { color: palette.fg }]}>{children}</Text>
    </View>
  );
}

const NOTICE = {
  warning: { bg: colors.warningSoft, fg: colors.warning },
  info: { bg: colors.primarySoft, fg: colors.primary },
  success: { bg: colors.successSoft, fg: colors.success },
  danger: { bg: colors.emergencySoft, fg: colors.danger },
} as const;

export function Title({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
      {children}
    </Text>
  );
}

export function Subtitle({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.subtitle}>
      {children}
    </Text>
  );
}

export function Body({ children, tone }: { children: string; tone?: 'muted' | 'error' }) {
  return (
    <Text
      accessibilityLiveRegion={tone === 'error' ? 'polite' : 'none'}
      style={[styles.body, tone === 'muted' && styles.muted, tone === 'error' && styles.error]}
    >
      {children}
    </Text>
  );
}

/** A white rounded surface that groups related content. */
export function Card({
  children,
  style,
  testID,
}: {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}) {
  return (
    <View testID={testID} style={[styles.card, style]}>
      {children}
    </View>
  );
}

/** The gradient banner at the top of a main screen. */
export function Hero({
  title,
  subtitle,
  icon = 'lungs',
}: {
  title: string;
  subtitle?: string;
  icon?: IconName;
}) {
  return (
    <LinearGradient
      colors={gradients.brand}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={[styles.hero, shadow.raised]}
    >
      <View style={styles.heroText}>
        <Text accessibilityRole="header" style={styles.heroTitle}>
          {title}
        </Text>
        {subtitle ? <Text style={styles.heroSubtitle}>{subtitle}</Text> : null}
      </View>
      <View style={styles.heroBadge}>
        <Icon name={icon} size={34} color={colors.onPrimary} />
      </View>
    </LinearGradient>
  );
}

/** A feature on the home screen: icon, name, one line on what it does. */
export function Tile({
  label,
  hint,
  icon,
  onPress,
  tint = colors.primary,
  delay = 0,
}: {
  label: string;
  hint?: string;
  icon: IconName;
  onPress: () => void;
  tint?: string;
  delay?: number;
}) {
  return (
    <FadeIn delay={delay} style={styles.tileWrap}>
      <PressScale
        accessibilityLabel={label}
        accessibilityHint={hint}
        onPress={onPress}
        style={[styles.tile, shadow.card]}
      >
        <View style={[styles.tileIcon, { backgroundColor: `${tint}1A` }]}>
          <Icon name={icon} size={26} color={tint} />
        </View>
        <Text style={styles.tileLabel} numberOfLines={2}>
          {label}
        </Text>
        {hint ? (
          <Text style={styles.tileHint} numberOfLines={2}>
            {hint}
          </Text>
        ) : null}
      </PressScale>
    </FadeIn>
  );
}

/** A spinner with its words, for any wait. */
export function Loading({ label }: { label: string }) {
  return (
    <View style={styles.loading} accessibilityLiveRegion="polite">
      <ActivityIndicator color={colors.primary} />
      <Text style={styles.loadingText}>{label}</Text>
    </View>
  );
}

/** Soft rings that keep spreading from behind the child (the emergency call). */
export function Pulse({
  children,
  color = colors.emergency,
}: {
  children: ReactNode;
  color?: string;
}) {
  const reduced = useReducedMotion();
  const wave = useState(() => new Animated.Value(0))[0];
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(
      Animated.timing(wave, {
        toValue: 1,
        duration: 1600,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
    );
    loop.start();
    return () => loop.stop();
  }, [reduced, wave]);
  const scale = wave.interpolate({ inputRange: [0, 1], outputRange: [1, 1.6] });
  const opacity = wave.interpolate({ inputRange: [0, 1], outputRange: [0.35, 0] });
  return (
    <View style={styles.pulse}>
      {reduced ? null : (
        <Animated.View
          pointerEvents="none"
          style={[styles.pulseRing, { backgroundColor: color, opacity, transform: [{ scale }] }]}
        />
      )}
      {children}
    </View>
  );
}

/** A labelled text field whose border lights up while it has focus. */
export function Field({
  label,
  hint,
  style,
  ...input
}: { label: string; hint?: string } & Omit<TextInputProps, 'accessibilityLabel'>) {
  const [focused, setFocused] = useState(false);
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        {...input}
        accessibilityLabel={label}
        placeholderTextColor={colors.muted}
        onFocus={(event) => {
          setFocused(true);
          input.onFocus?.(event);
        }}
        onBlur={(event) => {
          setFocused(false);
          input.onBlur?.(event);
        }}
        style={[styles.input, focused && styles.inputFocused, style]}
      />
      {hint ? <Text style={styles.fieldHint}>{hint}</Text> : null}
    </View>
  );
}

/** A labelled value with a coloured dot (results, scores, status). */
export function Badge({
  label,
  tone = 'info',
}: {
  label: string;
  tone?: 'warning' | 'info' | 'success' | 'danger';
}) {
  const palette = NOTICE[tone];
  return (
    <View style={[styles.badge, { backgroundColor: palette.bg }]}>
      <View style={[styles.badgeDot, { backgroundColor: palette.fg }]} />
      <Text style={[styles.badgeText, { color: palette.fg }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    backgroundColor: colors.surface,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  logo: {
    width: 34,
    height: 34,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  appName: { fontSize: type.body, fontWeight: '800', color: colors.text, letterSpacing: 0.2 },
  sos: {
    minHeight: MIN_TOUCH - 8,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    backgroundColor: colors.emergency,
  },
  sosText: { color: colors.onEmergency, fontWeight: '700', fontSize: type.small },
  headerActions: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  language: {
    minHeight: MIN_TOUCH - 8,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: spacing.sm,
    borderRadius: radius.pill,
    backgroundColor: colors.primarySoft,
  },
  languageText: { color: colors.primary, fontWeight: '800', fontSize: type.caption },
  content: { padding: spacing.md, paddingBottom: spacing.xl * 2 },
  stack: { gap: spacing.md, width: '100%', maxWidth: 640, alignSelf: 'center' },
  notice: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.sm,
    padding: spacing.sm + 2,
    borderRadius: radius.sm,
  },
  noticeText: { flex: 1, fontSize: type.caption + 1, lineHeight: 20, fontWeight: '500' },
  title: { fontSize: type.title, fontWeight: '800', color: colors.text, letterSpacing: -0.3 },
  subtitle: { fontSize: type.subtitle, fontWeight: '700', color: colors.text },
  body: { fontSize: type.body, color: colors.text, lineHeight: 25 },
  muted: { color: colors.muted },
  error: { color: colors.error, fontWeight: '600' },
  button: {
    minHeight: MIN_TOUCH + 6,
    borderRadius: radius.md,
    overflow: 'hidden',
  },
  gradientFill: { flex: 1, borderRadius: radius.md },
  buttonInner: {
    flex: 1,
    minHeight: MIN_TOUCH + 6,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
  },
  compact: { minHeight: MIN_TOUCH, paddingHorizontal: spacing.md },
  primary: { backgroundColor: colors.primary },
  secondary: {
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.primary,
  },
  ghost: { backgroundColor: colors.primarySoft },
  emergency: { backgroundColor: colors.emergency },
  disabled: { opacity: 0.5 },
  buttonText: { fontSize: type.button, fontWeight: '700', textAlign: 'center' },
  choice: {
    minHeight: MIN_TOUCH + 4,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  choiceSelected: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  choiceText: { fontSize: type.body, color: colors.text, fontWeight: '600', flex: 1 },
  choiceTextSelected: { color: colors.primary },
  pill: {
    minHeight: MIN_TOUCH,
    paddingHorizontal: spacing.md,
    borderRadius: radius.pill,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  pillSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  pillText: { fontSize: type.small, fontWeight: '600', color: colors.text },
  pillTextSelected: { color: colors.onPrimary },
  iconButton: {
    width: MIN_TOUCH + 4,
    height: MIN_TOUCH + 4,
    borderRadius: (MIN_TOUCH + 4) / 2,
    backgroundColor: colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: spacing.md,
    gap: spacing.sm,
    ...shadow.card,
  },
  hero: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: radius.lg,
    padding: spacing.lg,
    gap: spacing.md,
  },
  heroText: { flex: 1, gap: spacing.xs },
  heroTitle: { color: colors.onPrimary, fontSize: type.hero - 4, fontWeight: '800' },
  heroSubtitle: { color: colors.onPrimary, fontSize: type.small, lineHeight: 21, opacity: 0.95 },
  heroBadge: {
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: 'rgba(255,255,255,0.16)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileWrap: { width: '48%' },
  tile: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: spacing.md,
    minHeight: 136,
    gap: spacing.sm,
  },
  tileIcon: {
    width: 48,
    height: 48,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileLabel: { fontSize: type.body, fontWeight: '700', color: colors.text },
  tileHint: { fontSize: type.caption, color: colors.muted, lineHeight: 18 },
  badge: {
    flexDirection: 'row',
    alignSelf: 'flex-start',
    alignItems: 'center',
    gap: spacing.xs + 2,
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: spacing.xs + 1,
    borderRadius: radius.pill,
  },
  loading: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.md,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
  },
  loadingText: { fontSize: type.body, color: colors.muted },
  pulse: { alignItems: 'center', justifyContent: 'center' },
  pulseRing: { position: 'absolute', width: 120, height: 120, borderRadius: 60 },
  field: { gap: spacing.xs + 2 },
  fieldLabel: { fontSize: type.small, fontWeight: '700', color: colors.text },
  fieldHint: { fontSize: type.caption, color: colors.muted, lineHeight: 18 },
  input: {
    minHeight: MIN_TOUCH + 6,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    fontSize: type.body + 1,
    color: colors.text,
    backgroundColor: colors.surface,
  },
  inputFocused: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  badgeDot: { width: 8, height: 8, borderRadius: 4 },
  badgeText: { fontSize: type.caption, fontWeight: '700' },
});
