import { describe, expect, it } from '@jest/globals';

import { colors, gradients } from './tokens';

// WCAG 2.2 relative luminance and contrast ratio.
function luminance(hex: string): number {
  const channel = (i: number) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
}

function contrast(a: string, b: string): number {
  const hi = Math.max(luminance(a), luminance(b));
  const lo = Math.min(luminance(a), luminance(b));
  return (hi + 0.05) / (lo + 0.05);
}

describe('design tokens', () => {
  // Every text colour on every background it is used on (AA: 4.5:1 for body text).
  const pairs: [string, string, string][] = [
    ['text on background', colors.text, colors.background],
    ['text on surface', colors.text, colors.surface],
    ['muted on background', colors.muted, colors.background],
    ['muted on surface', colors.muted, colors.surface],
    ['white on primary', colors.onPrimary, colors.primary],
    ['white on emergency', colors.onEmergency, colors.emergency],
    ['primary on soft', colors.primary, colors.primarySoft],
    ['primary on surface', colors.primary, colors.surface],
    ['warning on soft', colors.warning, colors.warningSoft],
    ['success on soft', colors.success, colors.successSoft],
    ['danger on soft', colors.danger, colors.emergencySoft],
    ['error on surface', colors.error, colors.surface],
    ...gradients.brand.map((stop): [string, string, string] => ['white on brand', '#FFFFFF', stop]),
    ...gradients.emergency.map((stop): [string, string, string] => [
      'white on emergency gradient',
      '#FFFFFF',
      stop,
    ]),
  ];

  it.each(pairs)('%s meets WCAG AA', (_name, foreground, background) => {
    expect(contrast(foreground, background)).toBeGreaterThanOrEqual(4.5);
  });
});
