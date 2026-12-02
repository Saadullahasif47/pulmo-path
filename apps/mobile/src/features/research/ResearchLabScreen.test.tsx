import { describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen } from '@testing-library/react-native';

import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { ResearchLabScreen } from './ResearchLabScreen';

const en = MESSAGES['en-PK'];

describe('ResearchLabScreen', () => {
  it('is labelled research-only and keeps Lung Check closed when the server has it off', async () => {
    const onOpen = jest.fn();
    await renderScreen(
      <ResearchLabScreen
        lungCheckAvailable={false}
        onOpenLungCheck={onOpen}
        onEmergency={jest.fn()}
      />,
    );

    expect(screen.queryByText(en['research.notice'])).toBeNull(); // no banner any more
    const lungCheck = screen.getByRole('button', { name: en['research.lungCheck'] });
    expect(lungCheck.props.accessibilityState).toEqual({ disabled: true });
    expect(screen.getByText(en['research.lungCheckUnavailable'])).toBeTruthy();
    await fireEvent.press(lungCheck);
    expect(onOpen).not.toHaveBeenCalled();
  });

  it('opens Lung Check when the server enables it', async () => {
    const onOpen = jest.fn();
    await renderScreen(
      <ResearchLabScreen lungCheckAvailable onOpenLungCheck={onOpen} onEmergency={jest.fn()} />,
    );

    await fireEvent.press(screen.getByRole('button', { name: en['research.lungCheck'] }));

    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(en['research.lungCheckUnavailable'])).toBeNull();
  });
});
