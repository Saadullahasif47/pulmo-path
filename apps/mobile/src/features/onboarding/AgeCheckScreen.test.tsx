import { describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen } from '@testing-library/react-native';

import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import type { AdultConfirmation } from './OnboardingProvider';
import { AgeCheckScreen } from './AgeCheckScreen';

const en = MESSAGES['en-PK'];

async function submit(year: string, confirm = false) {
  const onAdult = jest.fn<(adult: AdultConfirmation) => void>();
  await renderScreen(
    <AgeCheckScreen onAdult={onAdult} onEmergency={jest.fn()} currentYear={2026} />,
  );
  await fireEvent.changeText(screen.getByLabelText(en['age.birthYear']), year);
  if (confirm) await fireEvent(screen.getByLabelText(en['age.confirmAdult']), 'valueChange', true);
  await fireEvent.press(screen.getByRole('button', { name: en['age.continue'] }));
  return onAdult;
}

describe('AgeCheckScreen (S23)', () => {
  it('blocks under 18 with the explanation and goes no further', async () => {
    const onAdult = await submit('2012', true);

    expect(screen.getByText(en['age.under18'])).toBeTruthy();
    expect(onAdult).not.toHaveBeenCalled();
  });

  it('asks the year someone turns 18 to confirm', async () => {
    const onAdult = await submit('2008');

    expect(screen.getByText(en['age.confirmationNeeded'])).toBeTruthy();
    expect(onAdult).not.toHaveBeenCalled();
  });

  it('lets an adult continue with the birth year', async () => {
    const onAdult = await submit('1990');

    expect(onAdult).toHaveBeenCalledWith({ birthYear: 1990, confirmsAdult: false });
  });

  it('lets a confirmed 18-year-old continue', async () => {
    const onAdult = await submit('2008', true);

    expect(onAdult).toHaveBeenCalledWith({ birthYear: 2008, confirmsAdult: true });
  });
});
