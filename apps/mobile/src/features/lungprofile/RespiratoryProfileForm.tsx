import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import {
  type RespiratoryProfile,
  type RespiratoryProfileUpdate,
  respiratoryProfile,
  setRespiratoryProfile,
} from '../../api/generated';
import { Body, Button, Card, Notice, Pill } from '../../design-system/components';
import { colors, spacing, type } from '../../design-system/tokens';
import { useI18n } from '../../i18n/I18nProvider';
import { type ProfileKey, profileText } from './profileText';

type Answers = Required<RespiratoryProfileUpdate>;
type ListField = 'conditions' | 'smoke_exposure' | 'triggers' | 'inhalers' | 'symptoms';

const CONDITIONS: Answers['conditions'] = [
  'asthma',
  'copd',
  'bronchiectasis',
  'post_tb_lung_disease',
  'interstitial_lung_disease',
  'other_lung_disease',
  'heart_disease',
  'diabetes',
];
const SMOKING: Answers['smoking'][] = ['never', 'former', 'current', 'unknown'];
const EXPOSURE: Answers['smoke_exposure'] = ['secondhand_smoke', 'biomass_cooking'];
const TRIGGERS: Answers['triggers'] = [
  'smoke',
  'dust',
  'cold_air',
  'exercise',
  'strong_smells',
  'pollen',
];
const INHALERS: Answers['inhalers'] = ['reliever', 'preventer'];
const SYMPTOMS: Answers['symptoms'] = [
  'cough',
  'breathlessness',
  'wheeze',
  'chest_tightness',
  'phlegm',
  'cough_2_weeks_or_more',
  'coughing_blood',
  'fever',
  'night_sweats',
  'weight_loss',
];

const EMPTY: Answers = {
  conditions: [],
  smoking: 'unknown',
  smoke_exposure: [],
  triggers: [],
  inhalers: [],
  symptoms: [],
};

function answersOf(profile: RespiratoryProfile): Answers {
  return {
    conditions: profile.conditions,
    smoking: profile.smoking,
    smoke_exposure: profile.smoke_exposure,
    triggers: profile.triggers,
    inhalers: profile.inhalers,
    symptoms: profile.symptoms,
  };
}

/**
 * Conditions, smoking, smoke at home, triggers, inhaler kinds (never doses) and current
 * symptoms. Shows the EPA sensitive-group note and, for any WHO TB symptom, TB-test advice;
 * it never says that a person has TB (decision log, 2026-11-29).
 */
export function RespiratoryProfileForm({
  onSaved,
}: { onSaved?: (profile: RespiratoryProfile) => void } = {}) {
  const { t, locale } = useI18n();
  const text = (key: ProfileKey) => profileText(locale, key);
  const [answers, setAnswers] = useState<Answers>(EMPTY);
  const [saved, setSaved] = useState<RespiratoryProfile | null>(null);
  const [problem, setProblem] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    let active = true;
    void call(() => respiratoryProfile()).then((result) => {
      if (!active) return;
      if (result.ok) {
        setSaved(result.data);
        setAnswers(answersOf(result.data));
      } else {
        setProblem(true);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const toggle = (field: ListField, value: string) => {
    setDone(false);
    setAnswers((current) => {
      const list = current[field] as string[];
      const next = list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
      return { ...current, [field]: next } as Answers;
    });
  };

  const save = async () => {
    const result = await call(() => setRespiratoryProfile({ body: answers }));
    if (!result.ok) {
      setProblem(true);
      return;
    }
    setProblem(false);
    setSaved(result.data);
    setAnswers(answersOf(result.data));
    setDone(true);
    onSaved?.(result.data);
  };

  const many = (field: ListField, options: readonly string[], prefix: string) => (
    <View style={styles.choices}>
      {options.map((option) => (
        <Pill
          key={option}
          label={text(`${prefix}.${option}` as ProfileKey)}
          selected={(answers[field] as string[]).includes(option)}
          onPress={() => toggle(field, option)}
        />
      ))}
    </View>
  );

  return (
    <View style={styles.form} testID="respiratory-profile">
      {saved?.tb_test_advised ? (
        <Card testID="tb-advice" style={styles.alert}>
          <Body tone="error">{text('tb.advice')}</Body>
          <Body tone="muted">{text('tb.source')}</Body>
        </Card>
      ) : null}
      {saved?.sensitive_group ? (
        <Notice icon="account-heart-outline" tone="info">
          {text('sensitive.yes')}
        </Notice>
      ) : null}

      <Card>
        <Text style={styles.question}>{text('section.conditions')}</Text>
        <Body tone="muted">{text('hint.multiple')}</Body>
        {many('conditions', CONDITIONS, 'condition')}
      </Card>

      <Card>
        <Text style={styles.question}>{text('section.smoking')}</Text>
        <View style={styles.choices}>
          {SMOKING.map((option) => (
            <Pill
              key={option}
              label={text(`smoking.${option}`)}
              selected={answers.smoking === option}
              onPress={() => {
                setDone(false);
                setAnswers((current) => ({ ...current, smoking: option }));
              }}
            />
          ))}
        </View>

        <Text style={styles.question}>{text('section.exposure')}</Text>
        {many('smoke_exposure', EXPOSURE, 'exposure')}
      </Card>

      <Card>
        <Text style={styles.question}>{text('section.triggers')}</Text>
        {many('triggers', TRIGGERS, 'trigger')}
      </Card>

      <Card>
        <Text style={styles.question}>{text('section.inhalers')}</Text>
        {many('inhalers', INHALERS, 'inhaler')}
      </Card>

      <Card>
        <Text style={styles.question}>{text('section.symptoms')}</Text>
        <Body tone="muted">{text('hint.symptoms')}</Body>
        {many('symptoms', SYMPTOMS, 'symptom')}
      </Card>

      <Button label={text('save')} icon="content-save-outline" onPress={() => void save()} />
      {done ? <Body>{t('profile.saved')}</Body> : null}
      {problem ? <Body tone="error">{t('error.generic')}</Body> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.md },
  question: { fontSize: type.body, fontWeight: '700', color: colors.text },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  alert: { borderLeftWidth: 6, borderLeftColor: colors.emergency },
});
