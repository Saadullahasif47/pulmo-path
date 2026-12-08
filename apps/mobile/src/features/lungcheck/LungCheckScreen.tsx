import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Image, StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import { type ConsentDocument, decide, documents, uploadXray } from '../../api/generated';
import {
  Body,
  Button,
  Card,
  Icon,
  Loading,
  Notice,
  Screen,
  Title,
  useReducedMotion,
} from '../../design-system/components';
import { colors, radius, spacing, type } from '../../design-system/tokens';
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
      variant="ghost"
      icon="image-outline"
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
    // Only the camera step needs the camera: a gallery photo goes on to the preview without it.
    if (step.kind === 'camera' && !permission) return <Loading label={t('common.loading')} />;
    if (step.kind === 'camera' && permission && !permission.granted) {
      return (
        <>
          <Body>{t('lungCheck.permissionNeeded')}</Body>
          {permission.canAskAgain ? (
            <Button
              label={t('lungCheck.allowCamera')}
              icon="camera-outline"
              onPress={() => void requestPermission()}
            />
          ) : (
            <Body tone="error">{t('lungCheck.cameraDenied')}</Body>
          )}
          {galleryButton}
        </>
      );
    }
    switch (step.kind) {
      case 'camera':
        return (
          <>
            <View style={styles.viewfinder}>
              <CameraView ref={camera} style={StyleSheet.absoluteFill} facing="back" />
              <ScanGuide />
            </View>
            <Notice icon="information-outline" tone="info">
              {t('lungCheck.guide')}
            </Notice>
            <Button
              label={t('lungCheck.take')}
              icon="camera-iris"
              onPress={() => void takePhoto()}
            />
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
              <Loading label={t('lungCheck.sending')} />
            ) : (
              <>
                <Button
                  label={t('lungCheck.send')}
                  icon="cloud-upload-outline"
                  onPress={() => void send(step.photo)}
                />
                <Button
                  label={t('lungCheck.retake')}
                  variant="ghost"
                  icon="camera-retake-outline"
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
          <Card style={styles.document}>
            <Text accessibilityRole="header" style={styles.documentTitle}>
              {step.document.title}
            </Text>
            <Text style={styles.documentBody}>{step.document.body}</Text>
            <Button
              label={t('consent.agree')}
              icon="check"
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
          </Card>
        );
      case 'received':
        return (
          <>
            <Card style={styles.received}>
              <View style={styles.doneIcon}>
                <Icon name="check-bold" size={34} color={colors.onPrimary} />
              </View>
              <Body>{t('lungCheck.received')}</Body>
            </Card>
            {onOpenMyXrays ? (
              <Button
                label={xrayText(locale, 'myXrays') ?? ''}
                icon="image-multiple-outline"
                onPress={onOpenMyXrays}
              />
            ) : null}
            <Button
              label={t('lungCheck.another')}
              variant="ghost"
              icon="camera-plus-outline"
              onPress={() => setStep({ kind: 'camera' })}
            />
          </>
        );
    }
  };

  return (
    <Screen onEmergency={onEmergency}>
      <Title>{t('lungCheck.title')}</Title>
      {body()}
      {problem ? <Body tone="error">{t(problem)}</Body> : null}
    </Screen>
  );
}

/** Four corner brackets and a slow scan line: where the film should sit in the frame. */
function ScanGuide() {
  const reduced = useReducedMotion();
  const sweep = useState(() => new Animated.Value(0))[0];
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(sweep, {
          toValue: 1,
          duration: 2200,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.timing(sweep, {
          toValue: 0,
          duration: 2200,
          easing: Easing.inOut(Easing.quad),
          useNativeDriver: true,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [reduced, sweep]);
  const [height, setHeight] = useState(0);
  const translateY = sweep.interpolate({ inputRange: [0, 1], outputRange: [0, height] });
  return (
    <View
      pointerEvents="none"
      style={styles.guide}
      onLayout={(event) => setHeight(event.nativeEvent.layout.height)}
    >
      <View style={[styles.corner, styles.topLeft]} />
      <View style={[styles.corner, styles.topRight]} />
      <View style={[styles.corner, styles.bottomLeft]} />
      <View style={[styles.corner, styles.bottomRight]} />
      {reduced ? null : (
        <Animated.View style={[styles.scanLine, { transform: [{ translateY }] }]} />
      )}
    </View>
  );
}

const CORNER = 36;

const styles = StyleSheet.create({
  viewfinder: {
    aspectRatio: 3 / 4,
    width: '100%',
    overflow: 'hidden',
    borderRadius: radius.lg,
    backgroundColor: '#000000',
  },
  guide: { position: 'absolute', top: '8%', bottom: '8%', left: '8%', right: '8%' },
  corner: { position: 'absolute', width: CORNER, height: CORNER, borderColor: colors.onPrimary },
  topLeft: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4, borderTopLeftRadius: 12 },
  topRight: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4, borderTopRightRadius: 12 },
  bottomLeft: {
    bottom: 0,
    left: 0,
    borderBottomWidth: 4,
    borderLeftWidth: 4,
    borderBottomLeftRadius: 12,
  },
  bottomRight: {
    bottom: 0,
    right: 0,
    borderBottomWidth: 4,
    borderRightWidth: 4,
    borderBottomRightRadius: 12,
  },
  scanLine: {
    position: 'absolute',
    left: 0,
    right: 0,
    top: 0,
    height: 2,
    backgroundColor: colors.accent,
    opacity: 0.9,
  },
  preview: {
    aspectRatio: 3 / 4,
    width: '100%',
    borderRadius: radius.lg,
    resizeMode: 'contain',
    backgroundColor: colors.text,
  },
  document: { gap: spacing.md },
  documentTitle: { fontSize: type.subtitle, fontWeight: '800', color: colors.text },
  documentBody: {
    fontSize: type.body,
    color: colors.text,
    lineHeight: 26,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radius.md,
    padding: spacing.md,
  },
  received: { alignItems: 'center', gap: spacing.md, paddingVertical: spacing.lg },
  doneIcon: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: colors.success,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
