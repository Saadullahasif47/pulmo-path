import { describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen } from '@testing-library/react-native';

import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { HomeScreen, type HomeTarget } from './HomeScreen';

describe('HomeScreen', () => {
  it('opens each feature, the emergency screen and signs out', async () => {
    const onOpen = jest.fn<(target: HomeTarget) => void>();
    const onEmergency = jest.fn();
    const onSignOut = jest.fn();
    const ur = MESSAGES['ur-PK'];
    await renderScreen(
      <HomeScreen onOpen={onOpen} onEmergency={onEmergency} onSignOut={onSignOut} />,
      'ur-PK',
    );

    for (const key of ['home.planner', 'home.profile', 'home.peakFlow'] as const) {
      await fireEvent.press(screen.getByRole('button', { name: ur[key] }));
    }
    await fireEvent.press(screen.getByRole('button', { name: ur['emergency.open'] }));
    await fireEvent.press(screen.getByRole('button', { name: ur['planner.signOut'] }));

    expect(onOpen.mock.calls.map(([target]) => target)).toEqual(['planner', 'profile', 'peakFlow']);
    expect(onEmergency).toHaveBeenCalledTimes(1);
    expect(onSignOut).toHaveBeenCalledTimes(1);
  });
});
