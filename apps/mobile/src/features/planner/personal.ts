// Personal air advice: the published EPA level of the plan, shifted by the person's own lung
// health (see summary/lungHealth.ts). EPA already gives separate steps for sensitive groups; this
// says which of them applies to this person and how strongly. Urdu and Roman Urdu are drafts.

import type { GuidanceOut, OptionOut } from '../../api/generated';
import type { Locale } from '../../i18n/messages';
import type { AirSensitivity } from '../summary/lungHealth';

export type PersonalRisk = 'low' | 'some' | 'high' | 'very_high';

// Follows the EPA AQI advice for each level. Healthy lungs: nothing to change up to "unhealthy
// for sensitive groups", "reduce" long or heavy exertion when unhealthy, "avoid" it when very
// unhealthy, and stay indoors when hazardous. Sensitive groups get each step one level earlier;
// lungs that need extra care today (see summary/lungHealth.ts) one level earlier again.
type Category = GuidanceOut['aqi_category'];
const RISK: Record<AirSensitivity, Record<Category, PersonalRisk>> = {
  normal: {
    good: 'low',
    moderate: 'low',
    unhealthy_for_sensitive_groups: 'low',
    unhealthy: 'some',
    very_unhealthy: 'high',
    hazardous: 'very_high',
  },
  sensitive: {
    good: 'low',
    moderate: 'some',
    unhealthy_for_sensitive_groups: 'some',
    unhealthy: 'high',
    very_unhealthy: 'very_high',
    hazardous: 'very_high',
  },
  high: {
    good: 'low',
    moderate: 'some',
    unhealthy_for_sensitive_groups: 'high',
    unhealthy: 'very_high',
    very_unhealthy: 'very_high',
    hazardous: 'very_high',
  },
};

/** EPA category plus the person's sensitivity, as one of four risk words. */
export function personalRisk(category: Category, air: AirSensitivity): PersonalRisk {
  return RISK[air]?.[category] ?? 'low';
}

/** Index of the option with the lowest exposure compared with the plan, if any is lower. */
export function lowestExposure(options: readonly OptionOut[]): number | null {
  let best: number | null = null;
  options.forEach((option, index) => {
    const value = option.relative_to_planned;
    if (value === null || value >= 100) return;
    const current = best === null ? null : options[best]?.relative_to_planned;
    if (current === null || current === undefined || value < current) best = index;
  });
  return best;
}

export const PERSONAL_KEYS = [
  'title',
  'risk.low',
  'risk.some',
  'risk.high',
  'risk.very_high',
  'do.low',
  'do.some',
  'do.high',
  'do.very_high',
  'because.normal',
  'because.sensitive',
  'because.high',
  'lowest',
  'unknown',
] as const;
export type PersonalKey = (typeof PERSONAL_KEYS)[number];

const en: Record<PersonalKey, string> = {
  title: 'For you',
  'risk.low': 'Low risk for you',
  'risk.some': 'Some risk for you',
  'risk.high': 'High risk for you',
  'risk.very_high': 'Very high risk for you',
  'do.low': 'Your plan is fine to go ahead. Enjoy your time outside.',
  'do.some':
    'You can go, but keep it lighter or shorter and take breaks. Carry your reliever if you have one.',
  'do.high':
    'Better to go later, make it shorter, or do it indoors. If you must go, keep it light and stay away from busy roads.',
  'do.very_high':
    'Stay indoors with windows closed and avoid activity outside. Use the option with the lowest number below.',
  'because.normal': 'Based on the air forecast. Your lung profile shows no extra sensitivity.',
  'because.sensitive': 'Your lung health makes polluted air affect you sooner.',
  'because.high': 'Your lung health needs extra care today, so polluted air affects you strongly.',
  lowest: 'Lowest exposure',
  unknown: 'Fill in your lung profile to get advice for you.',
};
const ur: Record<PersonalKey, string> = {
  title: 'آپ کے لیے',
  'risk.low': 'آپ کے لیے کم خطرہ',
  'risk.some': 'آپ کے لیے کچھ خطرہ',
  'risk.high': 'آپ کے لیے زیادہ خطرہ',
  'risk.very_high': 'آپ کے لیے بہت زیادہ خطرہ',
  'do.low': 'آپ اپنا منصوبہ جاری رکھ سکتے ہیں۔ باہر وقت کا لطف اٹھائیں۔',
  'do.some': 'آپ جا سکتے ہیں، لیکن ہلکا یا مختصر رکھیں اور وقفے لیں۔ اگر انہیلر ہے تو ساتھ رکھیں۔',
  'do.high':
    'بہتر ہے بعد میں جائیں، وقت کم کریں یا گھر کے اندر کریں۔ اگر جانا ضروری ہو تو ہلکا رکھیں اور مصروف سڑکوں سے دور رہیں۔',
  'do.very_high':
    'کھڑکیاں بند کر کے گھر کے اندر رہیں اور باہر کام سے بچیں۔ نیچے سب سے کم نمبر والا اختیار استعمال کریں۔',
  'because.normal': 'ہوا کی پیشگوئی کی بنیاد پر۔ آپ کے پروفائل میں اضافی حساسیت نہیں۔',
  'because.sensitive': 'آپ کے پھیپھڑوں کی صحت کی وجہ سے آلودہ ہوا آپ پر جلد اثر کرتی ہے۔',
  'because.high': 'آج آپ کے پھیپھڑوں کو زیادہ احتیاط چاہیے، اس لیے آلودہ ہوا کا اثر زیادہ ہے۔',
  lowest: 'سب سے کم آلودگی',
  unknown: 'اپنے لیے مشورہ دیکھنے کے لیے پھیپھڑوں کا پروفائل بھریں۔',
};
const urLatn: Record<PersonalKey, string> = {
  title: 'Aap ke liye',
  'risk.low': 'Aap ke liye kam khatra',
  'risk.some': 'Aap ke liye kuch khatra',
  'risk.high': 'Aap ke liye zyada khatra',
  'risk.very_high': 'Aap ke liye bohat zyada khatra',
  'do.low': 'Aap apna mansooba jaari rakh sakte hain. Bahar waqt ka lutf uthayein.',
  'do.some':
    'Aap ja sakte hain, lekin halka ya mukhtasar rakhein aur waqfe lein. Agar inhaler hai to saath rakhein.',
  'do.high':
    'Behtar hai baad mein jayein, waqt kam karein ya ghar ke andar karein. Agar jana zaroori ho to halka rakhein aur masroof sarkon se door rahein.',
  'do.very_high':
    'Khirkiyan band kar ke ghar ke andar rahein aur bahar kaam se bachein. Neeche sab se kam number wala option istemal karein.',
  'because.normal': 'Hawa ki peshgoi ki bunyaad par. Aap ke profile mein izafi hassasiyat nahin.',
  'because.sensitive':
    'Aap ke phephron ki sehat ki wajah se aaloodah hawa aap par jald asar karti hai.',
  'because.high':
    'Aaj aap ke phephron ko zyada ehtiyaat chahiye, is liye aaloodah hawa ka asar zyada hai.',
  lowest: 'Sab se kam aaloodgi',
  unknown: 'Apne liye mashwara dekhne ke liye phephron ka profile bharein.',
};

const TEXT: Record<Locale, Record<PersonalKey, string>> = {
  'en-PK': en,
  'ur-PK': ur,
  'ur-Latn-PK': urLatn,
};

export function personalText(locale: Locale, key: PersonalKey): string {
  return TEXT[locale][key];
}
