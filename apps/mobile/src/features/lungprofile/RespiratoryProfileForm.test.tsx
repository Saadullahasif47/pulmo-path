import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { RespiratoryProfile } from '../../api/generated';
import { LOCALES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { PROFILE_KEYS, PROFILE_TEXT } from './profileText';
import { RespiratoryProfileForm } from './RespiratoryProfileForm';

jest.mock('../../api/generated', () => ({
  respiratoryProfile: jest.fn(),
  setRespiratoryProfile: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const getProfile = api.respiratoryProfile as unknown as jest.Mock<() => Promise<Reply>>;
const saveProfile = api.setRespiratoryProfile as unknown as jest.Mock<
  (o: { body: unknown }) => Promise<Reply>
>;
const en = PROFILE_TEXT['en-PK'];

const stored = (over: Partial<RespiratoryProfile> = {}): RespiratoryProfile => ({
  conditions: [],
  smoking: 'unknown',
  smoke_exposure: [],
  triggers: [],
  inhalers: [],
  symptoms: [],
  symptoms_reported_at: null,
  sensitive_group: false,
  tb_test_advised: false,
  updated_at: null,
  ...over,
});

describe('profile texts', () => {
  it.each(LOCALES)('%s has every key, each with text, never "safe"', (locale) => {
    for (const key of PROFILE_KEYS) {
      const text = PROFILE_TEXT[locale][key];
      expect(text.trim().length).toBeGreaterThan(0);
      expect(text.toLowerCase()).not.toMatch(/\bsafe\b/);
    }
  });
});

describe('RespiratoryProfileForm', () => {
  beforeEach(() => {
    getProfile.mockReset();
    saveProfile.mockReset();
  });

  it('sends the chosen answers and shows the TB-test advice the server returns', async () => {
    getProfile.mockResolvedValue({ data: stored() });
    saveProfile.mockResolvedValue({
      data: stored({
        conditions: ['asthma'],
        smoking: 'former',
        symptoms: ['night_sweats'],
        sensitive_group: true,
        tb_test_advised: true,
      }),
    });
    await renderScreen(<RespiratoryProfileForm />);
    await waitFor(() => expect(getProfile).toHaveBeenCalled());
    expect(screen.queryByTestId('tb-advice')).toBeNull();

    await fireEvent.press(screen.getByRole('button', { name: en['condition.asthma'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['smoking.former'] }));
    await fireEvent.press(screen.getByRole('button', { name: en['symptom.night_sweats'] }));
    await fireEvent.press(screen.getByRole('button', { name: en.save }));

    expect(saveProfile.mock.calls[0]?.[0].body).toEqual({
      conditions: ['asthma'],
      smoking: 'former',
      smoke_exposure: [],
      triggers: [],
      inhalers: [],
      symptoms: ['night_sweats'],
    });
    expect(await screen.findByText(en['tb.advice'])).toBeTruthy();
    expect(screen.getByText(en['sensitive.yes'])).toBeTruthy();
  });

  it('pressing an answer again removes it', async () => {
    getProfile.mockResolvedValue({ data: stored({ triggers: ['dust'] }) });
    saveProfile.mockResolvedValue({ data: stored() });
    await renderScreen(<RespiratoryProfileForm />);
    await waitFor(() => expect(getProfile).toHaveBeenCalled());

    await fireEvent.press(await screen.findByRole('button', { name: en['trigger.dust'] }));
    await fireEvent.press(screen.getByRole('button', { name: en.save }));

    expect(saveProfile.mock.calls[0]?.[0].body).toMatchObject({ triggers: [] });
  });
});
