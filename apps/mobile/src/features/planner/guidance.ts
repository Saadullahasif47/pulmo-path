// Published smog guidance shown with a Smog Planner result (server: published-guidance-v1).
//
// English follows the US EPA "Air Quality Guide for Particle Pollution" (EPA-452/F-23-002,
// February 2023) as closely as possible, with the WHO Q&A "Air pollution: personal interventions
// and risk communication" (4 October 2024) for masks and indoor air. Nothing here is LungGuard's
// own clinical advice; the partner doctor may replace it (rule table, gate G2). The Urdu and Roman
// Urdu texts are DRAFT translations pending the review in
// docs/clinical/urdu_review_and_comprehension_plan.md. Decision log, 2026-11-29.

import type { Locale } from '../../i18n/messages';

export const GUIDANCE_KEYS = [
  'category.good',
  'category.moderate',
  'category.unhealthy_for_sensitive_groups',
  'category.unhealthy',
  'category.very_unhealthy',
  'category.hazardous',
  'level',
  'basis',
  'heading.sensitive',
  'heading.everyone',
  'heading.tips',
  'noneForOthers',
  'action.great_day_active',
  'action.consider_shorter_less_intense',
  'action.symptoms_take_it_easier',
  'action.shorter_less_intense',
  'action.ok_active_more_breaks',
  'action.watch_symptoms',
  'action.asthma_action_plan',
  'action.heart_symptoms_contact_provider',
  'action.avoid_long_intense',
  'action.consider_reschedule_indoors',
  'action.reduce_long_intense_more_breaks',
  'action.avoid_all_outdoor_activity',
  'action.reschedule_or_indoors',
  'action.remain_indoors_low_activity',
  'tip.away_from_busy_roads',
  'tip.indoor_particles',
  'tip.mask_respirator_only',
  'tip.heat_caution',
  'source',
] as const;
export type GuidanceKey = (typeof GUIDANCE_KEYS)[number];

const en: Record<GuidanceKey, string> = {
  'category.good': 'Good',
  'category.moderate': 'Moderate',
  'category.unhealthy_for_sensitive_groups': 'Unhealthy for sensitive groups',
  'category.unhealthy': 'Unhealthy',
  'category.very_unhealthy': 'Very unhealthy',
  'category.hazardous': 'Hazardous',
  level: 'Air during your plan: {category} (PM2.5 up to {value} µg/m³)',
  basis:
    'This level uses the worst hour of the forecast during your plan. Official levels use a 24-hour average.',
  'heading.sensitive': 'If you have a lung or heart condition',
  'heading.everyone': 'Everyone else',
  'heading.tips': 'More ways to protect yourself',
  noneForOthers: 'No special steps are needed for others at this level.',
  'action.great_day_active': "It's a great day to be active outside.",
  'action.consider_shorter_less_intense':
    'Consider making outdoor activities shorter and less intense.',
  'action.symptoms_take_it_easier':
    'Watch for symptoms such as coughing or shortness of breath. These are signs to take it easier.',
  'action.shorter_less_intense': 'Make outdoor activities shorter and less intense.',
  'action.ok_active_more_breaks': "It's OK to be active outdoors, but take more breaks.",
  'action.watch_symptoms': 'Watch for symptoms such as coughing or shortness of breath.',
  'action.asthma_action_plan':
    'People with asthma: follow your asthma action plan and keep your quick-relief medicine handy.',
  'action.heart_symptoms_contact_provider':
    'People with heart disease: palpitations, shortness of breath or unusual tiredness may mean a serious problem. If you have any of these, contact your doctor.',
  'action.avoid_long_intense': 'Avoid long or intense outdoor activities.',
  'action.consider_reschedule_indoors': 'Consider rescheduling or moving activities indoors.',
  'action.reduce_long_intense_more_breaks':
    'Reduce long or intense activities, and take more breaks outdoors.',
  'action.avoid_all_outdoor_activity': 'Avoid all physical activity outdoors.',
  'action.reschedule_or_indoors':
    'Reschedule to a time when the air is better, or move activities indoors.',
  'action.remain_indoors_low_activity': 'Stay indoors and keep activity levels low.',
  'tip.away_from_busy_roads': 'Exercise away from busy roads.',
  'tip.indoor_particles':
    'Smog gets indoors too. Do not smoke or burn incense, wood or candles indoors. Cooking smoke also adds to it. An air cleaner with a HEPA filter helps if you have one.',
  'tip.mask_respirator_only':
    'Masks: the WHO does not recommend them as a general measure. Only a certified, tight-fitting N95, KN95 or FFP2 mask filters fine smog particles. Cloth and surgical masks give little protection. With a lung or heart condition, a tight mask can make breathing harder.',
  'tip.heat_caution':
    'In very hot weather, staying inside with the windows closed can be dangerous. Go somewhere cooler if you get too hot.',
  source:
    'Advice from the US EPA Air Quality Guide for Particle Pollution (2023) and the World Health Organization (2024). Not yet reviewed by our partner doctor, and not a replacement for your own doctor.',
};

const ur: Record<GuidanceKey, string> = {
  'category.good': 'اچھی',
  'category.moderate': 'درمیانی',
  'category.unhealthy_for_sensitive_groups': 'حساس افراد کے لیے نقصان دہ',
  'category.unhealthy': 'نقصان دہ',
  'category.very_unhealthy': 'بہت نقصان دہ',
  'category.hazardous': 'خطرناک',
  level: 'آپ کے پروگرام کے دوران ہوا: {category} (PM2.5 زیادہ سے زیادہ {value} µg/m³)',
  basis:
    'یہ درجہ آپ کے پروگرام کے دوران پیش گوئی کے سب سے خراب گھنٹے سے لیا گیا ہے۔ سرکاری درجے 24 گھنٹے کی اوسط سے بنتے ہیں۔',
  'heading.sensitive': 'اگر آپ کو پھیپھڑوں یا دل کی بیماری ہے',
  'heading.everyone': 'باقی سب کے لیے',
  'heading.tips': 'اپنی حفاظت کے مزید طریقے',
  noneForOthers: 'اس درجے پر باقی لوگوں کے لیے کوئی خاص قدم ضروری نہیں۔',
  'action.great_day_active': 'باہر سرگرم رہنے کے لیے بہت اچھا دن ہے۔',
  'action.consider_shorter_less_intense': 'باہر کی سرگرمیاں مختصر اور ہلکی کرنے پر غور کریں۔',
  'action.symptoms_take_it_easier':
    'کھانسی یا سانس پھولنے جیسی علامات پر نظر رکھیں۔ یہ آرام سے کام لینے کی نشانیاں ہیں۔',
  'action.shorter_less_intense': 'باہر کی سرگرمیاں مختصر اور ہلکی کریں۔',
  'action.ok_active_more_breaks': 'باہر سرگرم رہ سکتے ہیں، لیکن زیادہ وقفے لیں۔',
  'action.watch_symptoms': 'کھانسی یا سانس پھولنے جیسی علامات پر نظر رکھیں۔',
  'action.asthma_action_plan':
    'دمہ کے مریض: اپنے دمہ کے ایکشن پلان پر عمل کریں اور فوری آرام والی دوا پاس رکھیں۔',
  'action.heart_symptoms_contact_provider':
    'دل کے مریض: دل کی دھڑکن تیز ہونا، سانس پھولنا یا غیر معمولی تھکن کسی سنگین مسئلے کی نشانی ہو سکتی ہے۔ ایسا ہو تو اپنے ڈاکٹر سے رابطہ کریں۔',
  'action.avoid_long_intense': 'باہر لمبی یا سخت سرگرمیوں سے پرہیز کریں۔',
  'action.consider_reschedule_indoors': 'سرگرمی کا وقت بدلنے یا اسے اندر کرنے پر غور کریں۔',
  'action.reduce_long_intense_more_breaks': 'لمبی یا سخت سرگرمیاں کم کریں اور باہر زیادہ وقفے لیں۔',
  'action.avoid_all_outdoor_activity': 'باہر ہر قسم کی جسمانی سرگرمی سے پرہیز کریں۔',
  'action.reschedule_or_indoors': 'جب ہوا بہتر ہو اس وقت کریں، یا سرگرمی اندر کریں۔',
  'action.remain_indoors_low_activity': 'گھر کے اندر رہیں اور سرگرمی کم رکھیں۔',
  'tip.away_from_busy_roads': 'مصروف سڑکوں سے دور ورزش کریں۔',
  'tip.indoor_particles':
    'اسموگ گھر کے اندر بھی آتی ہے۔ اندر سگریٹ نہ پئیں اور اگربتی، لکڑی یا موم بتی نہ جلائیں۔ کھانا پکانے کا دھواں بھی بڑھاتا ہے۔ اگر HEPA فلٹر والا ایئر کلینر ہو تو مدد کرتا ہے۔',
  'tip.mask_respirator_only':
    'ماسک: عالمی ادارہ صحت انہیں عام طور پر تجویز نہیں کرتا۔ صرف منظور شدہ اور اچھی طرح فٹ N95، KN95 یا FFP2 ماسک باریک ذرات روکتا ہے۔ کپڑے اور سرجیکل ماسک بہت کم بچاتے ہیں۔ پھیپھڑوں یا دل کی بیماری میں تنگ ماسک سانس لینا مشکل کر سکتا ہے۔',
  'tip.heat_caution':
    'بہت گرم موسم میں کھڑکیاں بند کر کے اندر رہنا خطرناک ہو سکتا ہے۔ زیادہ گرمی لگے تو کسی ٹھنڈی جگہ جائیں۔',
  source:
    'یہ مشورہ امریکی ادارے EPA کی گائیڈ (2023) اور عالمی ادارہ صحت (2024) سے لیا گیا ہے۔ ابھی ہمارے پارٹنر ڈاکٹر نے اس کا جائزہ نہیں لیا، اور یہ آپ کے اپنے ڈاکٹر کے مشورے کا متبادل نہیں۔',
};

const urLatn: Record<GuidanceKey, string> = {
  'category.good': 'Achhi',
  'category.moderate': 'Darmiyani',
  'category.unhealthy_for_sensitive_groups': 'Hassas afraad ke liye nuqsan deh',
  'category.unhealthy': 'Nuqsan deh',
  'category.very_unhealthy': 'Bohat nuqsan deh',
  'category.hazardous': 'Khatarnak',
  level: 'Aap ke program ke dauran hawa: {category} (PM2.5 zyada se zyada {value} µg/m³)',
  basis:
    'Yeh darja aap ke program ke dauran forecast ke sab se kharab ghante se liya gaya hai. Sarkari darje 24 ghante ki average se bante hain.',
  'heading.sensitive': 'Agar aap ko phephron ya dil ki bimari hai',
  'heading.everyone': 'Baqi sab ke liye',
  'heading.tips': 'Apni hifazat ke mazeed tareeqe',
  noneForOthers: 'Is darje par baqi logon ke liye koi khaas qadam zaroori nahin.',
  'action.great_day_active': 'Bahar active rehne ke liye bohat achha din hai.',
  'action.consider_shorter_less_intense':
    'Bahar ki sargarmiyan mukhtasar aur halki karne par ghaur karein.',
  'action.symptoms_take_it_easier':
    'Khansi ya saans phoolne jaisi alamaat par nazar rakhein. Yeh aaram se kaam lene ki nishaniyan hain.',
  'action.shorter_less_intense': 'Bahar ki sargarmiyan mukhtasar aur halki karein.',
  'action.ok_active_more_breaks': 'Bahar active reh sakte hain, lekin zyada waqfe lein.',
  'action.watch_symptoms': 'Khansi ya saans phoolne jaisi alamaat par nazar rakhein.',
  'action.asthma_action_plan':
    'Dama ke mareez: apne dama ke action plan par amal karein aur fori aaram wali dawa paas rakhein.',
  'action.heart_symptoms_contact_provider':
    'Dil ke mareez: dil ki dharkan tez hona, saans phoolna ya ghair mamooli thakan kisi sangeen masle ki nishani ho sakti hai. Aisa ho to apne doctor se rabta karein.',
  'action.avoid_long_intense': 'Bahar lambi ya sakht sargarmiyon se parhez karein.',
  'action.consider_reschedule_indoors':
    'Sargarmi ka waqt badalne ya usay andar karne par ghaur karein.',
  'action.reduce_long_intense_more_breaks':
    'Lambi ya sakht sargarmiyan kam karein aur bahar zyada waqfe lein.',
  'action.avoid_all_outdoor_activity': 'Bahar har qisam ki jismani sargarmi se parhez karein.',
  'action.reschedule_or_indoors': 'Jab hawa behtar ho us waqt karein, ya sargarmi andar karein.',
  'action.remain_indoors_low_activity': 'Ghar ke andar rahein aur sargarmi kam rakhein.',
  'tip.away_from_busy_roads': 'Masroof sarkon se door warzish karein.',
  'tip.indoor_particles':
    'Smog ghar ke andar bhi aati hai. Andar cigarette na piyein aur agarbatti, lakri ya mom batti na jalayein. Khana pakane ka dhuan bhi barhata hai. Agar HEPA filter wala air cleaner ho to madad karta hai.',
  'tip.mask_respirator_only':
    'Mask: WHO inhein aam tor par tajweez nahin karta. Sirf manzoor shuda aur achhi tarah fit N95, KN95 ya FFP2 mask bareek zarrat rokta hai. Kapre aur surgical mask bohat kam bachate hain. Phephron ya dil ki bimari mein tang mask saans lena mushkil kar sakta hai.',
  'tip.heat_caution':
    'Bohat garam mausam mein khirkiyan band kar ke andar rehna khatarnak ho sakta hai. Zyada garmi lage to kisi thandi jagah jayein.',
  source:
    'Yeh mashwara Amreeki idare EPA ki guide (2023) aur WHO (2024) se liya gaya hai. Abhi hamare partner doctor ne iska jaiza nahin liya, aur yeh aap ke apne doctor ke mashware ka mutabadil nahin.',
};

export const GUIDANCE_TEXT: Record<Locale, Record<GuidanceKey, string>> = {
  'en-PK': en,
  'ur-PK': ur,
  'ur-Latn-PK': urLatn,
};

function isKey(key: string): key is GuidanceKey {
  return (GUIDANCE_KEYS as readonly string[]).includes(key);
}

/** The text for a server code in this language, or null for a code this app does not know. */
export function guidanceText(
  locale: Locale,
  key: string,
  values: Record<string, string | number> = {},
): string | null {
  if (!isKey(key)) return null;
  return GUIDANCE_TEXT[locale][key].replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}
