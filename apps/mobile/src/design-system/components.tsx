import type { ReactNode } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useI18n } from '../i18n/I18nProvider';
import { colors, MIN_TOUCH, spacing, type } from './tokens';

type ButtonProps = {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary' | 'emergency';
  disabled?: boolean;
};

export function Button({ label, onPress, variant = 'primary', disabled = false }: ButtonProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={[styles.button, styles[variant], disabled && styles.disabled]}
    >
      <Text style={[styles.buttonText, variant === 'secondary' && styles.secondaryText]}>
        {label}
      </Text>
    </Pressable>
  );
}

/**
 * Every screen: the app name, the always-visible emergency entry (works offline, Section 12),
 * the research label and, in a draft language, the translation notice.
 */
export function Screen({
  children,
  onEmergency,
}: {
  children: ReactNode;
  onEmergency?: () => void;
}) {
  const { rtl, t, isDraftTranslation } = useI18n();
  return (
    <SafeAreaView style={[styles.safe, { direction: rtl ? 'rtl' : 'ltr' }]}>
      <View style={styles.header}>
        <Text accessibilityRole="header" style={styles.appName}>
          {t('app.name')}
        </Text>
        {onEmergency ? (
          <Button label={t('emergency.open')} onPress={onEmergency} variant="emergency" />
        ) : null}
      </View>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.notice}>{t('app.researchNotice')}</Text>
        {isDraftTranslation ? (
          <Text style={styles.notice}>{t('translation.draftNotice')}</Text>
        ) : null}
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}

export function Title({ children }: { children: string }) {
  return (
    <Text accessibilityRole="header" style={styles.title}>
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

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
  },
  appName: { fontSize: type.body, fontWeight: '700', color: colors.text },
  content: { padding: spacing.md, gap: spacing.md },
  notice: {
    backgroundColor: colors.notice,
    color: colors.text,
    fontSize: type.small,
    padding: spacing.sm,
    borderRadius: 6,
  },
  title: { fontSize: type.title, fontWeight: '700', color: colors.text },
  body: { fontSize: type.body, color: colors.text, lineHeight: 24 },
  muted: { color: colors.muted },
  error: { color: colors.error, fontWeight: '600' },
  button: {
    minHeight: MIN_TOUCH,
    paddingHorizontal: spacing.md,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primary: { backgroundColor: colors.primary },
  secondary: { backgroundColor: colors.background, borderWidth: 1, borderColor: colors.primary },
  emergency: { backgroundColor: colors.emergency },
  disabled: { opacity: 0.5 },
  buttonText: { color: colors.onPrimary, fontSize: type.button, fontWeight: '600' },
  secondaryText: { color: colors.primary },
});
