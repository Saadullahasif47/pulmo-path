import { describe, expect, it } from '@jest/globals';
import { render, screen } from '@testing-library/react-native';

import { HOME_TEXT, HomeScreen } from './HomeScreen';

describe('HomeScreen', () => {
  // `await` works whether this library version's render is synchronous or asynchronous.
  it('shows the app name as an accessible header', async () => {
    await render(<HomeScreen />);

    expect(screen.getByRole('header', { name: HOME_TEXT.title })).toBeTruthy();
  });

  it('labels the app as a research prototype', async () => {
    await render(<HomeScreen />);

    expect(screen.getByText(HOME_TEXT.status)).toBeTruthy();
  });
});
