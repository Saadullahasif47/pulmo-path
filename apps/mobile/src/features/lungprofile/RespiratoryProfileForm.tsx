import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { call } from '../../api/errors';
import {
  type RespiratoryProfile,
  type RespiratoryProfileUpdate,
  respiratoryProfile,
  setRespiratoryProfile,
} from '../../api/generated';
import { Body, Button } from '../../design-system/components';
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
export function RespiratoryProfileForm() {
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
  };

  const many = (field: ListField, options: readonly string[], prefix: string) => (
    <View style={styles.choices}>
      {options.map((option) => (
        <Button
          key={option}
          label={text(`${prefix}.${option}` as ProfileKey)}
          variant={(answers[field] as string[]).includes(option) ? 'primary' : 'secondary'}
          onPress={() => toggle(field, option)}
        />
      ))}
    </View>
  );

  return (
    <View style={styles.form} testID="respiratory-profile">
      {saved?.tb_test_advised ? (
        <View style={styles.alert} testID="tb-advice">
          <Body tone="error">{text('tb.advice')}</Body>
          <Body tone="muted">{text('tb.source')}</Body>
        </View>
      ) : null}
      {saved?.sensitive_group ? <Body>{text('sensitive.yes')}</Body> : null}

      <Text style={styles.question}>{text('section.conditions')}</Text>
      <Body tone="muted">{text('hint.multiple')}</Body>
      {many('conditions', CONDITIONS, 'condition')}

      <Text style={styles.question}>{text('section.smoking')}</Text>
      <View style={styles.choices}>
        {SMOKING.map((option) => (
          <Button
            key={option}
            label={text(`smoking.${option}`)}
            variant={answers.smoking === option ? 'primary' : 'secondary'}
            onPress={() => {
              setDone(false);
              setAnswers((current) => ({ ...current, smoking: option }));
            }}
          />
        ))}
      </View>

      <Text style={styles.question}>{text('section.exposure')}</Text>
      {many('smoke_exposure', EXPOSURE, 'exposure')}

      <Text style={styles.question}>{text('section.triggers')}</Text>
      {many('triggers', TRIGGERS, 'trigger')}

      <Text style={styles.question}>{text('section.inhalers')}</Text>
      {many('inhalers', INHALERS, 'inhaler')}

      <Text style={styles.question}>{text('section.symptoms')}</Text>
      <Body tone="muted">{text('hint.symptoms')}</Body>
      {many('symptoms', SYMPTOMS, 'symptom')}

      <Button label={text('save')} onPress={() => void save()} />
      {done ? <Body>{t('profile.saved')}</Body> : null}
      {problem ? <Body tone="error">{t('error.generic')}</Body> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.sm },
  question: { fontSize: type.body, fontWeight: '600', color: colors.text, marginTop: spacing.sm },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  alert: {
    gap: spacing.xs,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: spacing.md,
  },
});
