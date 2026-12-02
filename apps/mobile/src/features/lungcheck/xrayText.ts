// Texts of the Lung Check upload list and result view (Track B, sandbox only; decision log
// 2026-11-29). The result wording follows the purposes of the plan's templates (rule table
// LC-001, S19, S20, S44, S45): research output only, TB is never confirmed here, a positive or
// unclear result points to a confirmatory test or a doctor's reading, and symptoms always need a
// doctor whatever the result. The partner doctor may replace it (gate G2). The Urdu and Roman
// Urdu texts are DRAFT translations pending review.

import type { Locale } from '../../i18n/messages';

export const XRAY_KEYS = [
  'gallery',
  'myXrays',
  'addXray',
  'empty',
  'received',
  'status.awaiting_model',
  'status.result_ready',
  'open',
  'example',
  'latestResult',
  'scoreHistory',
  'scoreHistoryLegend',
  'allUploads',
  'exampleBanner',
  'result.title',
  'decision.screen-positive-research',
  'decision.screen-negative-research',
  'decision.abstain',
  'decision.rejected-quality',
  'next.screen-positive-research',
  'next.screen-negative-research',
  'next.abstain',
  'next.rejected-quality',
  'score',
  'zones.title',
  'zones.count',
  'zones.legend',
  'zones.patientRight',
  'zones.patientLeft',
  'zone.RU',
  'zone.RM',
  'zone.RL',
  'zone.LU',
  'zone.LM',
  'zone.LL',
  'quality.reasons',
  'reason.blurred',
  'reason.glare',
  'reason.out_of_distribution',
  'reason.two_lungs_not_found',
  'reason.lungs_too_small',
  'reason.lungs_too_large',
  'notDiagnosis',
  'model',
] as const;
export type XrayKey = (typeof XRAY_KEYS)[number];

const en: Record<XrayKey, string> = {
  gallery: 'Choose from gallery',
  myXrays: 'My X-rays',
  addXray: 'Add a chest X-ray (optional)',
  empty: 'You have not added any X-rays yet.',
  received: 'Sent {date}',
  'status.awaiting_model':
    'Waiting for the research model. Results appear here once it is released.',
  'status.result_ready': 'Result ready',
  open: 'See result',
  example: 'See an example result screen',
  latestResult: 'Your latest result',
  scoreHistory: 'Your scores over time',
  scoreHistoryLegend:
    'Each bar is one X-ray, oldest on the left. Red bars found signs that may suggest TB.',
  allUploads: 'All your X-rays',
  exampleBanner: 'EXAMPLE ONLY: made-up values to show the screen. This is not your result.',
  'result.title': 'Lung Check result (research)',
  'decision.screen-positive-research': 'Signs that can be seen with TB were found.',
  'decision.screen-negative-research': 'No signs of TB were found by this research model.',
  'decision.abstain': 'The result is not clear enough.',
  'decision.rejected-quality': 'This photo could not be read reliably.',
  'next.screen-positive-research':
    'This does not mean you have TB. Please get a confirmatory test (such as GeneXpert) soon. TB tests and treatment are free at government TB centres.',
  'next.screen-negative-research':
    'This does not rule TB out. If you have a cough for 2 weeks or more, fever, night sweats or weight loss, see a doctor anyway.',
  'next.abstain': 'Please ask a doctor to read this X-ray.',
  'next.rejected-quality':
    'Please take the photo again: flat, sharp, without glare, whole X-ray in the frame.',
  score: 'Research score: {score} out of 100',
  'zones.title': 'Where in the lungs',
  'zones.count': '{count} of 6 lung zones show signs',
  'zones.legend':
    'Highlighted zones show signs. The patient’s right lung is on the left, as on an X-ray.',
  'zones.patientRight': 'Right lung',
  'zones.patientLeft': 'Left lung',
  'zone.RU': 'Upper',
  'zone.RM': 'Middle',
  'zone.RL': 'Lower',
  'zone.LU': 'Upper',
  'zone.LM': 'Middle',
  'zone.LL': 'Lower',
  'quality.reasons': 'Why:',
  'reason.blurred': 'the photo is blurred',
  'reason.glare': 'there is glare on the photo',
  'reason.out_of_distribution': 'it does not look like the chest X-rays the model learned from',
  'reason.two_lungs_not_found': 'both lungs could not be found',
  'reason.lungs_too_small': 'the lungs look too small in the photo',
  'reason.lungs_too_large': 'the lungs fill too much of the photo',
  notDiagnosis: 'Research output only. It is not a diagnosis and does not replace a doctor.',
  model: 'Model version: {version}',
};

const ur: Record<XrayKey, string> = {
  gallery: 'گیلری سے منتخب کریں',
  myXrays: 'میرے ایکسرے',
  addXray: 'سینے کا ایکسرے شامل کریں (اختیاری)',
  empty: 'آپ نے ابھی کوئی ایکسرے شامل نہیں کیا۔',
  received: '{date} کو بھیجا',
  'status.awaiting_model': 'تحقیقی ماڈل کا انتظار ہے۔ ماڈل جاری ہونے پر نتیجہ یہاں آئے گا۔',
  'status.result_ready': 'نتیجہ تیار ہے',
  open: 'نتیجہ دیکھیں',
  example: 'نتیجے کی مثال والی اسکرین دیکھیں',
  latestResult: 'آپ کا تازہ ترین نتیجہ',
  scoreHistory: 'وقت کے ساتھ آپ کے اسکور',
  scoreHistoryLegend:
    'ہر بار ایک ایکسرے ہے، پرانا بائیں طرف۔ سرخ بار میں ٹی بی کی ممکنہ علامات ملیں۔',
  allUploads: 'آپ کے تمام ایکسرے',
  exampleBanner: 'صرف مثال: اسکرین دکھانے کے لیے فرضی اعداد۔ یہ آپ کا نتیجہ نہیں۔',
  'result.title': 'لنگ چیک کا نتیجہ (تحقیق)',
  'decision.screen-positive-research': 'ایسی نشانیاں ملیں جو ٹی بی میں نظر آ سکتی ہیں۔',
  'decision.screen-negative-research': 'اس تحقیقی ماڈل کو ٹی بی کی کوئی نشانی نہیں ملی۔',
  'decision.abstain': 'نتیجہ کافی واضح نہیں۔',
  'decision.rejected-quality': 'یہ تصویر قابل اعتماد طریقے سے پڑھی نہیں جا سکی۔',
  'next.screen-positive-research':
    'اس کا مطلب یہ نہیں کہ آپ کو ٹی بی ہے۔ براہ کرم جلد تصدیقی ٹیسٹ (جیسے جین ایکسپرٹ) کروائیں۔ سرکاری ٹی بی مراکز پر ٹیسٹ اور علاج مفت ہے۔',
  'next.screen-negative-research':
    'اس سے ٹی بی کو رد نہیں کیا جا سکتا۔ اگر 2 ہفتے یا زیادہ سے کھانسی، بخار، رات کو پسینہ یا وزن کم ہو رہا ہو تو پھر بھی ڈاکٹر کو دکھائیں۔',
  'next.abstain': 'براہ کرم یہ ایکسرے کسی ڈاکٹر کو دکھائیں۔',
  'next.rejected-quality':
    'براہ کرم تصویر دوبارہ لیں: سیدھی، صاف، بغیر چمک کے، اور پورا ایکسرے فریم میں ہو۔',
  score: 'تحقیقی اسکور: 100 میں سے {score}',
  'zones.title': 'پھیپھڑوں میں کہاں',
  'zones.count': '6 میں سے {count} حصوں میں نشانیاں ہیں',
  'zones.legend': 'نمایاں حصوں میں نشانیاں ہیں۔ ایکسرے کی طرح مریض کا دایاں پھیپھڑا بائیں طرف ہے۔',
  'zones.patientRight': 'دایاں پھیپھڑا',
  'zones.patientLeft': 'بایاں پھیپھڑا',
  'zone.RU': 'اوپر',
  'zone.RM': 'درمیان',
  'zone.RL': 'نیچے',
  'zone.LU': 'اوپر',
  'zone.LM': 'درمیان',
  'zone.LL': 'نیچے',
  'quality.reasons': 'وجہ:',
  'reason.blurred': 'تصویر دھندلی ہے',
  'reason.glare': 'تصویر پر چمک ہے',
  'reason.out_of_distribution': 'یہ ان ایکسرے جیسی نہیں لگتی جن سے ماڈل نے سیکھا',
  'reason.two_lungs_not_found': 'دونوں پھیپھڑے نہیں مل سکے',
  'reason.lungs_too_small': 'تصویر میں پھیپھڑے بہت چھوٹے ہیں',
  'reason.lungs_too_large': 'تصویر میں پھیپھڑے بہت زیادہ جگہ گھیرتے ہیں',
  notDiagnosis: 'صرف تحقیقی نتیجہ۔ یہ تشخیص نہیں اور ڈاکٹر کا متبادل نہیں۔',
  model: 'ماڈل ورژن: {version}',
};

const urLatn: Record<XrayKey, string> = {
  gallery: 'Gallery se muntakhib karein',
  myXrays: 'Mere X-ray',
  addXray: 'Seene ka X-ray shamil karein (ikhtiyari)',
  empty: 'Aap ne abhi koi X-ray shamil nahin kiya.',
  received: '{date} ko bheja',
  'status.awaiting_model':
    'Tehqeeqi model ka intezar hai. Model jaari hone par nateeja yahan aaye ga.',
  'status.result_ready': 'Nateeja tayyar hai',
  open: 'Nateeja dekhein',
  example: 'Nateeje ki misaal wali screen dekhein',
  latestResult: 'Aap ka taaza tareen nateeja',
  scoreHistory: 'Waqt ke saath aap ke score',
  scoreHistoryLegend:
    'Har bar ek X-ray hai, purana baen taraf. Surkh bar mein TB ki mumkina alamaat milin.',
  allUploads: 'Aap ke tamam X-ray',
  exampleBanner: 'Sirf misaal: screen dikhane ke liye farzi adad. Yeh aap ka nateeja nahin.',
  'result.title': 'Lung Check ka nateeja (tehqeeq)',
  'decision.screen-positive-research': 'Aisi nishaniyan milin jo TB mein nazar aa sakti hain.',
  'decision.screen-negative-research': 'Is tehqeeqi model ko TB ki koi nishani nahin mili.',
  'decision.abstain': 'Nateeja kaafi wazeh nahin.',
  'decision.rejected-quality': 'Yeh tasveer qabil-e-aitmaad tareeqe se parhi nahin ja saki.',
  'next.screen-positive-research':
    'Iska matlab yeh nahin ke aap ko TB hai. Barah-e-karam jald tasdeeqi test (jaise GeneXpert) karwayein. Sarkari TB markaz par test aur ilaj muft hai.',
  'next.screen-negative-research':
    'Is se TB ko radd nahin kiya ja sakta. Agar 2 hafte ya zyada se khansi, bukhar, raat ko paseena ya wazan kam ho raha ho to phir bhi doctor ko dikhayein.',
  'next.abstain': 'Barah-e-karam yeh X-ray kisi doctor ko dikhayein.',
  'next.rejected-quality':
    'Barah-e-karam tasveer dobara lein: seedhi, saaf, baghair chamak ke, aur poora X-ray frame mein ho.',
  score: 'Tehqeeqi score: 100 mein se {score}',
  'zones.title': 'Phephron mein kahan',
  'zones.count': '6 mein se {count} hisson mein nishaniyan hain',
  'zones.legend':
    'Numayan hisson mein nishaniyan hain. X-ray ki tarah mareez ka dayan phephra baayen taraf hai.',
  'zones.patientRight': 'Dayan phephra',
  'zones.patientLeft': 'Bayan phephra',
  'zone.RU': 'Oopar',
  'zone.RM': 'Darmiyan',
  'zone.RL': 'Neeche',
  'zone.LU': 'Oopar',
  'zone.LM': 'Darmiyan',
  'zone.LL': 'Neeche',
  'quality.reasons': 'Wajah:',
  'reason.blurred': 'tasveer dhundli hai',
  'reason.glare': 'tasveer par chamak hai',
  'reason.out_of_distribution': 'yeh un X-ray jaisi nahin lagti jin se model ne seekha',
  'reason.two_lungs_not_found': 'dono phephre nahin mil sake',
  'reason.lungs_too_small': 'tasveer mein phephre bohat chhote hain',
  'reason.lungs_too_large': 'tasveer mein phephre bohat zyada jagah gherte hain',
  notDiagnosis: 'Sirf tehqeeqi nateeja. Yeh tashkhees nahin aur doctor ka mutabadil nahin.',
  model: 'Model version: {version}',
};

export const XRAY_TEXT: Record<Locale, Record<XrayKey, string>> = {
  'en-PK': en,
  'ur-PK': ur,
  'ur-Latn-PK': urLatn,
};

function isKey(key: string): key is XrayKey {
  return (XRAY_KEYS as readonly string[]).includes(key);
}

export function xrayText(
  locale: Locale,
  key: string,
  values: Record<string, string | number> = {},
): string | null {
  if (!isKey(key)) return null;
  return XRAY_TEXT[locale][key].replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}
