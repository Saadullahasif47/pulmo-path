// Design tokens (Master Plan Section 13: large text, high contrast, 48 dp touch targets).
//
// Palette: a deep clinical teal for trust and calm (the blue-green family most health products
// use), warm amber and coral only as accents, and a cool off-white background so white cards
// lift off it. Every text colour meets WCAG 2.2 AA (4.5:1) on the backgrounds it is used on;
// tokens.test.ts checks the pairs.
export const colors = {
  background: '#F4F7F8',
  surface: '#FFFFFF',
  surfaceMuted: '#EEF3F4',
  text: '#0F2A33',
  muted: '#4A5E66',
  primary: '#0B6E77',
  primaryDark: '#0A5961',
  primarySoft: '#E4F3F3',
  onPrimary: '#FFFFFF',
  accent: '#F2A541',
  emergency: '#C23A2E',
  onEmergency: '#FFFFFF',
  emergencySoft: '#FDECEA',
  danger: '#A3301F',
  success: '#17703F',
  successSoft: '#E6F4EC',
  warning: '#7A4B00',
  warningSoft: '#FFF3D9',
  notice: '#FFF3D9',
  border: '#DCE5E8',
  error: '#C23A2E',
  overlay: 'rgba(15, 42, 51, 0.06)',
  // Feature tints: icons only (3:1 on their 10% backgrounds), never text.
  blue: '#3B6FD8',
  amber: '#B7791F',
  violet: '#7B4FC9',
} as const;

/** Header and hero gradient, dark to light teal; white text stays above 5:1 on both ends. */
export const gradients = {
  brand: ['#0A5961', '#0B6E77'] as const,
  emergency: ['#A3301F', '#C23A2E'] as const,
};

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

export const radius = { sm: 10, md: 16, lg: 22, pill: 999 } as const;

export const type = {
  body: 17,
  small: 15,
  caption: 13,
  title: 28,
  subtitle: 20,
  button: 17,
  hero: 30,
} as const;

/** Soft, low shadow: depth without looking heavy (iOS shadow, Android elevation). */
export const shadow = {
  card: {
    shadowColor: '#0F2A33',
    shadowOpacity: 0.08,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 6 },
    elevation: 3,
  },
  raised: {
    shadowColor: '#0A5961',
    shadowOpacity: 0.22,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
    elevation: 5,
  },
} as const;

/** Motion: short and calm; everything also works with animations off. */
export const motion = { fast: 120, base: 240, slow: 420, stagger: 60 } as const;

export const MIN_TOUCH = 48;
