// User-interface text in the three app languages (Master Plan Section 13: BCP-47 en-PK, ur-PK
// right-to-left, ur-Latn-PK left-to-right). Whole sentences only: never build a sentence from
// translated pieces. Clinical wording (emergency, referral, action-plan, Lung Check results) is
// not here: it comes only from the clinician-signed templates (rule table, gate G2).
//
// English is the source. The Urdu and Roman Urdu texts are DRAFT translations until they pass the
// review in docs/clinical/urdu_review_and_comprehension_plan.md; the app says so on screen.

export const LOCALES = ['ur-PK', 'ur-Latn-PK', 'en-PK'] as const;
export type Locale = (typeof LOCALES)[number];

export const TRANSLATION_STATUS: Record<Locale, 'source' | 'draft_pending_review'> = {
  'en-PK': 'source',
  'ur-PK': 'draft_pending_review',
  'ur-Latn-PK': 'draft_pending_review',
};

// Each language's own name, shown in the language picker.
export const LANGUAGE_NAMES: Record<Locale, string> = {
  'ur-PK': 'اردو',
  'ur-Latn-PK': 'Roman Urdu',
  'en-PK': 'English',
};

const en = {
  'app.name': 'LungGuard AI',
  'app.researchNotice': 'Research prototype. Not a diagnosis and not for clinical use.',
  'translation.draftNotice': 'This translation is a draft and has not been reviewed yet.',
  'language.title': 'Choose your language',
  'welcome.start': 'Get started',
  'emergency.open': 'Emergency',
  'emergency.title': 'Emergency',
  'emergency.call': 'Call Rescue 1122',
  'emergency.pendingTemplate':
    'Emergency guidance approved by the partner doctor will appear here after sign-off.',
  'emergency.callUnavailable': 'This device cannot make calls. Dial 1122 from a phone.',
  'age.title': 'Your age',
  'age.explanation': 'LungGuard is for adults aged 18 and over.',
  'age.birthYear': 'Year of birth',
  'age.confirmAdult': 'I am 18 or older',
  'age.continue': 'Continue',
  'age.under18': 'LungGuard is for adults aged 18 and over, so an account cannot be created.',
  'age.invalidYear': 'Enter a valid year of birth.',
  'age.confirmationNeeded': 'Please confirm that you are 18 or older.',
} as const;

export type MessageKey = keyof typeof en;
export type Messages = Record<MessageKey, string>;

const ur: Messages = {
  'app.name': 'LungGuard AI',
  'app.researchNotice': 'تحقیقی نمونہ۔ یہ تشخیص نہیں ہے اور طبی استعمال کے لیے نہیں ہے۔',
  'translation.draftNotice': 'یہ ترجمہ ابتدائی مسودہ ہے اور ابھی اس کا جائزہ نہیں لیا گیا۔',
  'language.title': 'اپنی زبان منتخب کریں',
  'welcome.start': 'شروع کریں',
  'emergency.open': 'ایمرجنسی',
  'emergency.title': 'ایمرجنسی',
  'emergency.call': 'ریسکیو 1122 کو کال کریں',
  'emergency.pendingTemplate':
    'پارٹنر ڈاکٹر کی منظوری کے بعد ایمرجنسی کی ہدایات یہاں دکھائی جائیں گی۔',
  'emergency.callUnavailable': 'یہ ڈیوائس کال نہیں کر سکتی۔ کسی فون سے 1122 ملائیں۔',
  'age.title': 'آپ کی عمر',
  'age.explanation': 'LungGuard صرف 18 سال یا اس سے زیادہ عمر کے بالغ افراد کے لیے ہے۔',
  'age.birthYear': 'پیدائش کا سال',
  'age.confirmAdult': 'میری عمر 18 سال یا اس سے زیادہ ہے',
  'age.continue': 'آگے بڑھیں',
  'age.under18':
    'LungGuard صرف 18 سال یا اس سے زیادہ عمر کے بالغ افراد کے لیے ہے، اس لیے اکاؤنٹ نہیں بنایا جا سکتا۔',
  'age.invalidYear': 'پیدائش کا درست سال درج کریں۔',
  'age.confirmationNeeded': 'براہ کرم تصدیق کریں کہ آپ کی عمر 18 سال یا اس سے زیادہ ہے۔',
};

const urLatn: Messages = {
  'app.name': 'LungGuard AI',
  'app.researchNotice':
    'Tehqeeqi namoona. Yeh tashkhees nahin hai aur tibbi istemal ke liye nahin hai.',
  'translation.draftNotice': 'Yeh tarjuma ibtidai masauda hai aur abhi iska jaiza nahin liya gaya.',
  'language.title': 'Apni zabaan chunein',
  'welcome.start': 'Shuru karein',
  'emergency.open': 'Emergency',
  'emergency.title': 'Emergency',
  'emergency.call': 'Rescue 1122 ko call karein',
  'emergency.pendingTemplate':
    'Partner doctor ki manzoori ke baad emergency ki hidayaat yahan dikhai jayengi.',
  'emergency.callUnavailable': 'Yeh device call nahin kar sakti. Kisi phone se 1122 milayein.',
  'age.title': 'Aap ki umar',
  'age.explanation': 'LungGuard sirf 18 saal ya us se zyada umar ke baaligh afraad ke liye hai.',
  'age.birthYear': 'Paidaish ka saal',
  'age.confirmAdult': 'Meri umar 18 saal ya us se zyada hai',
  'age.continue': 'Aage barhein',
  'age.under18':
    'LungGuard sirf 18 saal ya us se zyada umar ke baaligh afraad ke liye hai, is liye account nahin banaya ja sakta.',
  'age.invalidYear': 'Paidaish ka durust saal darj karein.',
  'age.confirmationNeeded':
    'Barah-e-karam tasdeeq karein ke aap ki umar 18 saal ya us se zyada hai.',
};

export const MESSAGES: Record<Locale, Messages> = {
  'en-PK': en,
  'ur-PK': ur,
  'ur-Latn-PK': urLatn,
};

export function isRtl(locale: Locale): boolean {
  return locale === 'ur-PK';
}
