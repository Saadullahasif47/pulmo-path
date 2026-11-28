import { describe, expect, it, jest } from '@jest/globals';
import { screen } from '@testing-library/react-native';

import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { ResearchLabScreen } from './ResearchLabScreen';

describe('ResearchLabScreen', () => {
  it('is labelled research-only and keeps Lung Check closed until the model is released', async () => {
    const en = MESSAGES['en-PK'];
    await renderScreen(<ResearchLabScreen onEmergency={jest.fn()} />);

    expect(screen.getByText(en['research.notice'])).toBeTruthy();
    const lungCheck = screen.getByRole('button', { name: en['research.lungCheck'] });
    expect(lungCheck.props.accessibilityState).toEqual({ disabled: true });
    expect(screen.getByText(en['research.lungCheckUnavailable'])).toBeTruthy();
  });
});
