// Design tokens (Master Plan Section 13: large text, high contrast, 48 dp touch targets).
export const colors = {
  background: '#FFFFFF',
  text: '#1B2426',
  muted: '#4F5B5E',
  primary: '#0F6F74',
  onPrimary: '#FFFFFF',
  emergency: '#B3261E',
  onEmergency: '#FFFFFF',
  notice: '#FFF4D6',
  border: '#C9D2D3',
  error: '#B3261E',
} as const;

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

export const type = { body: 17, small: 15, title: 26, button: 18 } as const;

export const MIN_TOUCH = 48;
