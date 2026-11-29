import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { useRef, useState } from 'react';
import { Image, StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { type ConsentDocument, decide, documents, uploadXray } from '../../api/generated';
import { Body, Button, Screen, Title } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import type { MessageKey } from '../../i18n/messages';
import { xrayText } from './xrayText';

// API refusals (services/api research domain) and what the person can do about each.
const UPLOAD_ERRORS: Record<string, MessageKey> = {
  network: 'error.network',
  image_too_large: 'lungCheck.photoTooLarge',
  image_too_many_pixels: 'lungCheck.photoTooLarge',
  image_too_small: 'lungCheck.photoTooSmall',
  image_type_mismatch: 'lungCheck.photoUnreadable',
  image_unsupported_type: 'lungCheck.photoUnreadable',
  image_not_an_image: 'lungCheck.photoUnreadable',
  not_found: 'research.lungCheckUnavailable',
};

type Mime = 'image/jpeg' | 'image/png';
type Photo = { uri: string; mime: Mime };
type Step =
  | { kind: 'camera' }
  | { kind: 'preview'; photo: Photo }
  | { kind: 'sending'; photo: Photo }
  | { kind: 'consent'; photo: Photo; document: ConsentDocument | null }
  | { kind: 'received' };

/** A gallery image's declared type, if the server accepts it (it sniffs the bytes as well). */
export function acceptedMime(mime: string | null | undefined): Mime | null {
  if (mime === 'image/jpeg' || mime === 'image/jpg') return 'image/jpeg';
  if (mime === 'image/png') return 'image/png';
  return null;
}

/** Opens the phone's gallery; never asks for EXIF, so no location data comes with the image. */
export async function pickFromGallery(): Promise<{ uri: string; mime: string | null } | null> {
  const picked = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ['images'],
    quality: 1,
    exif: false,
  });
  const asset = picked.canceled ? undefined : picked.assets[0];
  return asset ? { uri: asset.uri, mime: asset.mimeType ?? null } : null;
}

/** Reads a captured photo as the raw upload body. */
export async function fileBlob(uri: string): Promise<Blob> {
  return (await fetch(uri)).blob();
}

/**
 * Lung Check capture (Track B, sandbox only; Section 10.5 item 1). Results need the released
 * research model (ML-4), so a sent photo is only "received" for now. Wording about results comes
 * from the clinician-signed LC-001 templates later; nothing here interprets an X-ray.
 */
export function LungCheckScreen({
  onEmergency,
  onOpenMyXrays,
  readFile = fileBlob,
  pickImage = pickFromGallery,
}: {
  onEmergency: () => void;
  onOpenMyXrays?: () => void;
  readFile?: (uri: string) => Promise<Blob>;
  pickImage?: () => Promise<{ uri: string; mime: string | null } | null>;
}) {
  const { t, locale } = useI18n();
  const [permission, requestPermission] = useCameraPermissions();
  const camera = useRef<CameraView>(null);
  const [step, setStep] = useState<Step>({ kind: 'camera' });
  const [problem, setProblem] = useState<MessageKey | null>(null);

  const takePhoto = async () => {
    // exif: false, so no location or device data is ever written into the photo.
    const photo = await camera.current?.takePictureAsync({ quality: 0.9, exif: false });
    if (photo?.uri) {
      setProblem(null);
      setStep({ kind: 'preview', photo: { uri: photo.uri, mime: 'image/jpeg' } });
    }
  };

  const chooseFromGallery = async () => {
    const picked = await pickImage();
    if (picked === null) return;
    const mime = acceptedMime(picked.mime);
    if (mime === null) {
      setProblem('lungCheck.photoUnreadable');
      return;
    }
    setProblem(null);
    setStep({ kind: 'preview', photo: { uri: picked.uri, mime } });
  };

  const galleryButton = (
    <Button
      label={xrayText(locale, 'gallery') ?? ''}
      variant="secondary"
      onPress={() => void chooseFromGallery()}
    />
  );

  const showConsent = async (photo: Photo) => {
    const found = await call(() => documents({ query: { language: locale } }));
    const document = found.ok
      ? (found.data.find((d) => d.consent_type === 'xray_processing') ?? null)
      : null;
    setStep({ kind: 'consent', photo, document });
  };

  const send = async (photo: Photo) => {
    setStep({ kind: 'sending', photo });
    let body: Blob;
    try {
      body = await readFile(photo.uri);
    } catch {
      setProblem('lungCheck.photoUnreadable');
      setStep({ kind: 'preview', photo });
      return;
    }
    const result = await call(() => uploadXray({ body, headers: { 'content-type': photo.mime } }));
    if (result.ok) {
      setProblem(null);
      setStep({ kind: 'received' });
      return;
    }
    if (result.code === 'consent_required') {
      setProblem(null);
      await showConsent(photo);
      return;
    }
    setProblem(UPLOAD_ERRORS[result.code] ?? 'error.generic');
    setStep({ kind: 'preview', photo });
  };

  const answerConsent = async (photo: Photo, document: ConsentDocument, granted: boolean) => {
    const result = await call(() =>
      decide({
        body: {
          consent_type: 'xray_processing',
          document_version: document.version,
          language: document.language,
          granted,
        },
      }),
    );
    if (!result.ok) {
      setProblem(result.code === 'network' ? 'error.network' : 'error.generic');
      return;
    }
    if (granted) {
      await send(photo);
    } else {
      setStep({ kind: 'camera' });
      setProblem('lungCheck.consentDeclined');
    }
  };

  const body = () => {
    if (!permission) return <Body tone="muted">{t('common.loading')}</Body>;
    if (!permission.granted) {
      return (
        <>
          <Body>{t('lungCheck.permissionNeeded')}</Body>
          {permission.canAskAgain ? (
            <Button label={t('lungCheck.allowCamera')} onPress={() => void requestPermission()} />
          ) : (
            <Body tone="error">{t('lungCheck.cameraDenied')}</Body>
          )}
          {step.kind === 'camera' ? galleryButton : null}
        </>
      );
    }
    switch (step.kind) {
      case 'camera':
        return (
          <>
            <View style={styles.viewfinder}>
              <CameraView ref={camera} style={StyleSheet.absoluteFill} facing="back" />
              <View pointerEvents="none" style={styles.guide} />
            </View>
            <Body>{t('lungCheck.guide')}</Body>
            <Button label={t('lungCheck.take')} onPress={() => void takePhoto()} />
            {galleryButton}
          </>
        );
      case 'preview':
      case 'sending':
        return (
          <>
            <Image
              source={{ uri: step.photo.uri }}
              style={styles.preview}
              accessibilityLabel={t('lungCheck.previewLabel')}
            />
            {step.kind === 'sending' ? (
              <Body tone="muted">{t('lungCheck.sending')}</Body>
            ) : (
              <>
                <Button label={t('lungCheck.send')} onPress={() => void send(step.photo)} />
                <Button
                  label={t('lungCheck.retake')}
                  variant="secondary"
                  onPress={() => setStep({ kind: 'camera' })}
                />
              </>
            )}
          </>
        );
      case 'consent':
        return step.document === null ? (
          <Body>{t('lungCheck.consentUnavailable')}</Body>
        ) : (
          <View style={styles.document}>
            <Text accessibilityRole="header" style={styles.documentTitle}>
              {step.document.title}
            </Text>
            <Text style={styles.documentBody}>{step.document.body}</Text>
            <Button
              label={t('consent.agree')}
              onPress={() => {
                if (step.document) void answerConsent(step.photo, step.document, true);
              }}
            />
            <Button
              label={t('consent.decline')}
              variant="secondary"
              onPress={() => {
                if (step.document) void answerConsent(step.photo, step.document, false);
              }}
            />
          </View>
        );
      case 'received':
        return (
          <>
            <Body>{t('lungCheck.received')}</Body>
            {onOpenMyXrays ? (
              <Button label={xrayText(locale, 'myXrays') ?? ''} onPress={onOpenMyXrays} />
            ) : null}
            <Button
              label={t('lungCheck.another')}
              variant="secondary"
              onPress={() => setStep({ kind: 'camera' })}
            />
          </>
        );
    }
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('lungCheck.title')}</Title>
      <Body tone="error">{t('research.notice')}</Body>
      {body()}
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  viewfinder: {
    aspectRatio: 3 / 4,
    width: '100%',
    overflow: 'hidden',
    borderRadius: 8,
    backgroundColor: '#000000',
  },
  guide: {
    position: 'absolute',
    top: '8%',
    bottom: '8%',
    left: '8%',
    right: '8%',
    borderWidth: 3,
    borderColor: colors.onPrimary,
    borderRadius: 6,
  },
  preview: { aspectRatio: 3 / 4, width: '100%', borderRadius: 8, resizeMode: 'contain' },
  document: { gap: spacing.md },
  documentTitle: { fontSize: type.body + 2, fontWeight: '700', color: colors.text },
  documentBody: { fontSize: type.body, color: colors.text, lineHeight: 24 },
});
