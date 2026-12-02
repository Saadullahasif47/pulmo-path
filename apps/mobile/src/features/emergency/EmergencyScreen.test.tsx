import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';
import * as Linking from 'expo-linking';

import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { EmergencyScreen, RESCUE_NUMBER } from './EmergencyScreen';

jest.mock('expo-linking', () => ({
  canOpenURL: jest.fn(),
  openURL: jest.fn(),
}));

const canOpenURL = jest.mocked(Linking.canOpenURL);
const openURL = jest.mocked(Linking.openURL);
const ur = MESSAGES['ur-PK'];

describe('EmergencyScreen', () => {
  beforeEach(() => {
    canOpenURL.mockReset();
    openURL.mockReset();
  });

  it('calls Rescue 1122 with no network or sign-in', async () => {
    canOpenURL.mockResolvedValue(true);
    openURL.mockResolvedValue(true);
    await renderScreen(<EmergencyScreen />, 'ur-PK');

    await fireEvent.press(screen.getByRole('button', { name: ur['emergency.call'] }));

    await waitFor(() => expect(openURL).toHaveBeenCalledWith(`tel:${RESCUE_NUMBER}`));
    expect(RESCUE_NUMBER).toBe('1122');
  });

  it('says how to call when the device cannot', async () => {
    canOpenURL.mockResolvedValue(false);
    await renderScreen(<EmergencyScreen />, 'ur-PK');

    await fireEvent.press(screen.getByRole('button', { name: ur['emergency.call'] }));

    expect(await screen.findByText(ur['emergency.callUnavailable'])).toBeTruthy();
    expect(openURL).not.toHaveBeenCalled();
  });

  it('shows when to call and the first-aid steps', async () => {
    await renderScreen(<EmergencyScreen />, 'en-PK');

    expect(screen.getByText(MESSAGES['en-PK']['emergency.when'])).toBeTruthy();
    expect(screen.getByText(MESSAGES['en-PK']['emergency.step1'])).toBeTruthy();
  });
});
