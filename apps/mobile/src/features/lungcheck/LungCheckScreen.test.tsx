import { beforeEach, describe, expect, it, jest } from '@jest/globals';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';

import * as api from '../../api/generated';
import type { ConsentDocument } from '../../api/generated';
import { MESSAGES } from '../../i18n/messages';
import { renderScreen } from '../../testing/render';
import { LungCheckScreen } from './LungCheckScreen';

type Permission = { granted: boolean; canAskAgain: boolean } | null;
// jest.mock factories may only use variables whose names start with "mock".
const mockPermission: { value: Permission } = { value: { granted: true, canAskAgain: true } };
const mockRequestPermission = jest.fn(async () => undefined);
const mockTakePictureAsync = jest.fn(async (_options: unknown) => ({ uri: 'file:///photo.jpg' }));

jest.mock('expo-camera', () => {
  const React = jest.requireActual<typeof import('react')>('react');
  const { View } = jest.requireActual<typeof import('react-native')>('react-native');
  return {
    useCameraPermissions: () => [mockPermission.value, mockRequestPermission],
    CameraView: React.forwardRef(function FakeCamera(_props: object, ref) {
      React.useImperativeHandle(ref, () => ({ takePictureAsync: mockTakePictureAsync }));
      return React.createElement(View, { testID: 'camera' });
    }),
  };
});
jest.mock('../../api/generated', () => ({
  uploadXray: jest.fn(),
  documents: jest.fn(),
  decide: jest.fn(),
  refresh: jest.fn(),
  signOut: jest.fn(),
}));

type Reply = { data?: unknown; error?: unknown };
const uploadXray = api.uploadXray as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const documents = api.documents as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const decide = api.decide as unknown as jest.Mock<(o: unknown) => Promise<Reply>>;
const en = MESSAGES['en-PK'];
const BLOB = { size: 3 } as unknown as Blob;
const XRAY_TERMS: ConsentDocument = {
  consent_type: 'xray_processing',
  version: 'x1',
  language: 'en-PK',
  title: 'Fixture X-ray consent',
  body: 'Fixture text (not a real consent).',
  body_sha256: 'x',
  published_at: '2026-11-28T00:00:00Z',
};

async function open() {
  const readFile = jest.fn(async (_uri: string) => BLOB);
  await renderScreen(<LungCheckScreen onEmergency={jest.fn()} readFile={readFile} />);
  return readFile;
}

async function photograph() {
  await fireEvent.press(screen.getByRole('button', { name: en['lungCheck.take'] }));
  await fireEvent.press(await screen.findByRole('button', { name: en['lungCheck.send'] }));
}

describe('LungCheckScreen', () => {
  beforeEach(() => {
    mockPermission.value = { granted: true, canAskAgain: true };
    for (const mock of [uploadXray, documents, decide]) mock.mockClear();
    mockTakePictureAsync.mockClear();
    mockRequestPermission.mockClear();
    uploadXray.mockReset();
  });

  it('takes a photo without EXIF and sends it as a JPEG', async () => {
    uploadXray.mockResolvedValue({ data: { status: 'received' } });
    const readFile = await open();

    expect(screen.getByText(en['lungCheck.guide'])).toBeTruthy();
    await photograph();

    expect(await screen.findByText(en['lungCheck.received'])).toBeTruthy();
    expect(mockTakePictureAsync).toHaveBeenCalledWith({ quality: 0.9, exif: false });
    expect(readFile).toHaveBeenCalledWith('file:///photo.jpg');
    expect(uploadXray).toHaveBeenCalledWith({
      body: BLOB,
      headers: { 'content-type': 'image/jpeg' },
    });
  });

  it('asks for the X-ray consent when the server needs it, then sends the same photo', async () => {
    uploadXray
      .mockResolvedValueOnce({ error: { code: 'consent_required' } })
      .mockResolvedValue({ data: { status: 'received' } });
    documents.mockResolvedValue({ data: [XRAY_TERMS] });
    decide.mockResolvedValue({ data: {} });
    await open();

    await photograph();
    await fireEvent.press(await screen.findByRole('button', { name: en['consent.agree'] }));

    expect(await screen.findByText(en['lungCheck.received'])).toBeTruthy();
    expect(decide).toHaveBeenCalledWith({
      body: {
        consent_type: 'xray_processing',
        document_version: 'x1',
        language: 'en-PK',
        granted: true,
      },
    });
    expect(uploadXray).toHaveBeenCalledTimes(2);
  });

  it('sends nothing when the consent is declined', async () => {
    uploadXray.mockResolvedValue({ error: { code: 'consent_required' } });
    documents.mockResolvedValue({ data: [XRAY_TERMS] });
    decide.mockResolvedValue({ data: {} });
    await open();

    await photograph();
    await fireEvent.press(await screen.findByRole('button', { name: en['consent.decline'] }));

    expect(await screen.findByText(en['lungCheck.consentDeclined'])).toBeTruthy();
    expect(uploadXray).toHaveBeenCalledTimes(1);
  });

  it('says when no X-ray consent text is published', async () => {
    uploadXray.mockResolvedValue({ error: { code: 'consent_required' } });
    documents.mockResolvedValue({ data: [] });
    await open();

    await photograph();

    expect(await screen.findByText(en['lungCheck.consentUnavailable'])).toBeTruthy();
  });

  it.each([
    ['image_too_small', en['lungCheck.photoTooSmall']],
    ['image_too_large', en['lungCheck.photoTooLarge']],
    ['image_type_mismatch', en['lungCheck.photoUnreadable']],
    ['network', en['error.network']],
    ['something_new', en['error.generic']],
  ])('explains a %s refusal and offers a retake', async (code, text) => {
    uploadXray.mockResolvedValue({ error: { code } });
    await open();

    await photograph();

    expect(await screen.findByText(text)).toBeTruthy();
    expect(screen.getByRole('button', { name: en['lungCheck.retake'] })).toBeTruthy();
  });

  it('asks for the camera, and explains when it was refused for good', async () => {
    mockPermission.value = { granted: false, canAskAgain: true };
    const first = await renderScreen(<LungCheckScreen onEmergency={jest.fn()} />);
    await fireEvent.press(screen.getByRole('button', { name: en['lungCheck.allowCamera'] }));
    expect(mockRequestPermission).toHaveBeenCalled();
    await first.unmount();

    mockPermission.value = { granted: false, canAskAgain: false };
    await renderScreen(<LungCheckScreen onEmergency={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(en['lungCheck.cameraDenied'])).toBeTruthy());
    expect(screen.queryByTestId('camera')).toBeNull();
  });
});

describe('LungCheckScreen gallery', () => {
  beforeEach(() => {
    mockPermission.value = { granted: true, canAskAgain: true };
    uploadXray.mockReset();
  });

  it('sends a PNG from the gallery with its own type, and links to My X-rays', async () => {
    uploadXray.mockResolvedValue({ data: { status: 'received' } });
    const onOpenMyXrays = jest.fn();
    const pickImage = jest.fn(async () => ({ uri: 'file:///xray.png', mime: 'image/png' }));
    await renderScreen(
      <LungCheckScreen
        onEmergency={jest.fn()}
        onOpenMyXrays={onOpenMyXrays}
        readFile={async () => BLOB}
        pickImage={pickImage}
      />,
    );

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    await fireEvent.press(await screen.findByRole('button', { name: en['lungCheck.send'] }));

    expect(uploadXray).toHaveBeenCalledWith({
      body: BLOB,
      headers: { 'content-type': 'image/png' },
    });
    await fireEvent.press(await screen.findByRole('button', { name: 'My X-rays' }));
    expect(onOpenMyXrays).toHaveBeenCalled();
  });

  it('offers the gallery even without camera permission, and refuses other file types', async () => {
    mockPermission.value = { granted: false, canAskAgain: false };
    const pickImage = jest.fn(async () => ({ uri: 'file:///x.heic', mime: 'image/heic' }));
    await renderScreen(<LungCheckScreen onEmergency={jest.fn()} pickImage={pickImage} />);

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));

    expect(await screen.findByText(en['lungCheck.photoUnreadable'])).toBeTruthy();
    expect(uploadXray).not.toHaveBeenCalled();
  });

  it('sends a gallery photo when the camera was never allowed', async () => {
    mockPermission.value = { granted: false, canAskAgain: true };
    uploadXray.mockResolvedValue({ data: { status: 'received' } });
    const pickImage = jest.fn(async () => ({ uri: 'file:///xray.jpg', mime: 'image/jpeg' }));
    await renderScreen(
      <LungCheckScreen onEmergency={jest.fn()} readFile={async () => BLOB} pickImage={pickImage} />,
    );

    await fireEvent.press(screen.getByRole('button', { name: 'Choose from gallery' }));
    await fireEvent.press(await screen.findByRole('button', { name: en['lungCheck.send'] }));

    expect(uploadXray).toHaveBeenCalledWith({
      body: BLOB,
      headers: { 'content-type': 'image/jpeg' },
    });
    expect(await screen.findByText(en['lungCheck.received'])).toBeTruthy();
  });
});
