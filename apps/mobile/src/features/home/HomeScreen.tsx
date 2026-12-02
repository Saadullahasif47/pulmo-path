import { StyleSheet, View } from 'react-native';

import { Button, FadeIn, Hero, Screen, Subtitle, Tile } from '../../design-system/components';
import { colors, motion, spacing } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import { healthText } from '../companion/healthText';
import { xrayText } from '../lungcheck/xrayText';
import type { LungHealth } from '../summary/lungHealth';
import { LungHealthCard } from '../summary/LungHealthCard';

export type HomeTarget =
  'planner' | 'profile' | 'healthCheck' | 'peakFlow' | 'researchLab' | 'myXrays';

export function HomeScreen({
  onOpen,
  onEmergency,
  onSignOut,
  researchLab = false,
  lungCheck = false,
  health = null,
}: {
  researchLab?: boolean;
  lungCheck?: boolean;
  health?: LungHealth | null;
  onOpen: (target: HomeTarget) => void;
  onEmergency: () => void;
  onSignOut: () => void;
}) {
  const { t, locale } = useI18n();
  const tiles = [
    {
      target: 'healthCheck',
      label: healthText(locale, 'home'),
      hint: t('home.healthHint'),
      icon: 'clipboard-pulse-outline',
      tint: colors.primary,
    },
    {
      target: 'profile',
      label: t('home.profile'),
      hint: t('home.profileHint'),
      icon: 'lungs',
      tint: colors.blue,
    },
    {
      target: 'planner',
      label: t('home.planner'),
      hint: t('home.plannerHint'),
      icon: 'weather-hazy',
      tint: colors.amber,
    },
    {
      target: 'peakFlow',
      label: t('home.peakFlow'),
      hint: t('home.peakFlowHint'),
      icon: 'chart-timeline-variant',
      tint: colors.violet,
    },
  ] as const;
  return (
    <Screen onEmergency={onEmergency}>
      <Hero title={t('home.greeting')} subtitle={t('home.subtitle')} icon="lungs" />
      <LungHealthCard
        health={health}
        compact
        onDetails={() => onOpen('profile')}
        onCreateProfile={() => onOpen('profile')}
      />
      <Subtitle>{t('home.tools')}</Subtitle>
      <View style={styles.grid}>
        {tiles.map((tile, index) => (
          <Tile
            key={tile.target}
            label={tile.label}
            hint={tile.hint}
            icon={tile.icon}
            tint={tile.tint}
            delay={index * motion.stagger}
            onPress={() => onOpen(tile.target)}
          />
        ))}
        {lungCheck ? (
          <Tile
            label={xrayText(locale, 'myXrays') ?? ''}
            hint={t('home.xrayHint')}
            icon="radiology-box-outline"
            tint={colors.emergency}
            delay={tiles.length * motion.stagger}
            onPress={() => onOpen('myXrays')}
          />
        ) : null}
        {researchLab ? (
          <Tile
            label={t('home.researchLab')}
            hint={t('home.researchHint')}
            icon="flask-outline"
            tint={colors.muted}
            delay={tiles.length * motion.stagger}
            onPress={() => onOpen('researchLab')}
          />
        ) : null}
      </View>
      <FadeIn delay={motion.slow}>
        <Button label={t('planner.signOut')} variant="ghost" icon="logout" onPress={onSignOut} />
      </FadeIn>
    </Screen>
  );
}

const styles = StyleSheet.create({
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    rowGap: spacing.md,
  },
});
