import { describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen } from '@testing-library/react-native';

import { LANGUAGE_NAMES, MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { WelcomeScreen } from './WelcomeScreen';

describe('WelcomeScreen', () => {
  it('shows the research label and switches language, marking Urdu as a draft', async () => {
    await renderScreen(<WelcomeScreen onStart={jest.fn()} onEmergency={jest.fn()} />);
    expect(screen.getByText(MESSAGES['en-PK']['app.researchNotice'])).toBeTruthy();
    expect(screen.queryByText(MESSAGES['en-PK']['translation.draftNotice'])).toBeNull();

    await fireEvent.press(screen.getByRole('button', { name: LANGUAGE_NAMES['ur-PK'] }));

    expect(screen.getByText(MESSAGES['ur-PK']['app.researchNotice'])).toBeTruthy();
    expect(screen.getByText(MESSAGES['ur-PK']['translation.draftNotice'])).toBeTruthy();
  });

  it('always offers the emergency screen and the start', async () => {
    const onStart = jest.fn();
    const onEmergency = jest.fn();
    const urLatn = MESSAGES['ur-Latn-PK'];
    await renderScreen(<WelcomeScreen onStart={onStart} onEmergency={onEmergency} />, 'ur-Latn-PK');

    await fireEvent.press(screen.getByRole('button', { name: urLatn['emergency.open'] }));
    await fireEvent.press(screen.getByRole('button', { name: urLatn['welcome.start'] }));

    expect(onEmergency).toHaveBeenCalledTimes(1);
    expect(onStart).toHaveBeenCalledTimes(1);
  });
});
