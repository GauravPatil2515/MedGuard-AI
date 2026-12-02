/**
 * Lightweight i18n skeleton for MedGuard AI / SAFE CAP⁺.
 *
 * Keeps the most practical, voice-first strings in Marathi, Hindi and English.
 * Anything that is not translated falls back to English, then to the key
 * itself, so a missing translation never breaks the UI.
 */

const STRINGS = {
  en: {
    appTitle: 'SAFE CAP⁺',
    home: "Today's Pills",
    homeShort: 'Pills',
    scan: 'Scan Bottle',
    scanShort: 'Scan',
    caregiver: 'Family Caregiver',
    caregiverShort: 'Family',
    copilot: 'Care Guide',
    more: 'More',
    taken: 'Taken',
    missed: 'Missed',
    warning: 'Safety Warning',
    offlineBadge: 'OFFLINE MODE',
    demoBadge: 'DEMO MODE',
    offlineMessage: 'Data unavailable — offline mode',
    retry: 'Retry',
    speakInstructions: 'Speak instructions',
    speaking: 'Speaking…',
    sayTaken: "Say 'taken'",
    markTaken: 'Mark as taken',
    listening: 'Listening…',
    heardTaken: 'Heard “taken” — logging dose',
    heardMissed: 'Heard “missed” — logging as missed',
    notUnderstood: 'Could not understand. Use the button instead.',
    voiceUnsupported: 'Voice recognition is not supported in this browser. Use the button instead.',
    speechUnsupported: 'Speech playback is not supported in this browser.',
    instructionPrefix: 'Take',
    instructionTime: 'at',
    instructionFood: 'with',
    criticalReminder: 'This is a critical medicine. Do not skip it.',
  },
  mr: {
    appTitle: 'SAFE CAP⁺',
    home: 'आजच्या गोळ्या',
    homeShort: 'गोळ्या',
    scan: 'बॉटल स्कॅन करा',
    scanShort: 'स्कॅन',
    caregiver: 'कुटुंब काळजीवाहक',
    caregiverShort: 'कुटुंब',
    copilot: 'औषध मार्गदर्शक',
    more: 'आणखी',
    taken: 'घेतली',
    missed: 'चुकली',
    warning: 'सुरक्षा इशारा',
    offlineBadge: 'ऑफलाइन मोड',
    demoBadge: 'डेमो मोड',
    offlineMessage: 'डेटा उपलब्ध नाही — ऑफलाइन मोड',
    retry: 'पुन्हा प्रयत्न करा',
    speakInstructions: 'सूचना बोला',
    speaking: 'बोलत आहे…',
    sayTaken: '“घेतली” म्हणा',
    markTaken: 'घेतली म्हणून नोंदवा',
    listening: 'ऐकत आहे…',
    heardTaken: '“घेतली” ऐकले — डोस नोंदवत आहे',
    heardMissed: '“चुकली” ऐकले — चुकली म्हणून नोंदवत आहे',
    notUnderstood: 'समजले नाही. खालील बटण वापरा.',
    voiceUnsupported: 'या ब्राउझरमध्ये आवाज ओळख समर्थित नाही. खालील बटण वापरा.',
    speechUnsupported: 'या ब्राउझरमध्ये आवाज वाजवणे समर्थित नाही.',
    instructionPrefix: 'घ्या',
    instructionTime: 'वेळ',
    instructionFood: 'सह',
    criticalReminder: 'ही महत्त्वाची औषधे आहेत. चुकवू नका.',
  },
  hi: {
    appTitle: 'SAFE CAP⁺',
    home: 'आज की गोलियाँ',
    homeShort: 'गोलियाँ',
    scan: 'बोतल स्कैन करें',
    scanShort: 'स्कैन',
    caregiver: 'परिवार देखभालकर्ता',
    caregiverShort: 'परिवार',
    copilot: 'दवा मार्गदर्शक',
    more: 'और',
    taken: 'ली गई',
    missed: 'छूट गई',
    warning: 'सुरक्षा चेतावनी',
    offlineBadge: 'ऑफ़लाइन मोड',
    demoBadge: 'डेमो मोड',
    offlineMessage: 'डेटा उपलब्ध नहीं — ऑफ़लाइन मोड',
    retry: 'फिर से प्रयास करें',
    speakInstructions: 'निर्देश बोलें',
    speaking: 'बोल रहे हैं…',
    sayTaken: '“ली गई” बोलें',
    markTaken: 'ली गई के रूप में दर्ज करें',
    listening: 'सुन रहे हैं…',
    heardTaken: '“ली गई” सुना — डोज दर्ज किया जा रहा है',
    heardMissed: '“छूट गई” सुना — छूट गया दर्ज किया जा रहा है',
    notUnderstood: 'समझ नहीं आया। नीचे दिया बटन इस्तेमाल करें।',
    voiceUnsupported: 'इस ब्राउज़र में आवाज पहचान समर्थित नहीं है। नीचे दिया बटन इस्तेमाल करें।',
    speechUnsupported: 'इस ब्राउज़र में आवाज चलाना समर्थित नहीं है।',
    instructionPrefix: 'लें',
    instructionTime: 'समय',
    instructionFood: 'साथ',
    criticalReminder: 'यह महत्वपूर्ण दवा है। इसे न छोड़ें।',
  },
};

function normalizeLang(lang) {
  const code = String(lang || 'en').toLowerCase();
  if (code.startsWith('mr')) return 'mr';
  if (code.startsWith('hi')) return 'hi';
  return 'en';
}

/** Translate a key for `lang`, falling back to English and then to the key. */
export function t(key, lang = 'en') {
  const code = normalizeLang(lang);
  return STRINGS[code]?.[key] ?? STRINGS.en[key] ?? key;
}

/** BCP-47 language tag used by the Web Speech APIs. */
export function speechLang(lang = 'en') {
  const code = normalizeLang(lang);
  if (code === 'mr') return 'mr-IN';
  if (code === 'hi') return 'hi-IN';
  return 'en-IN';
}

export const supportedLanguages = ['mr', 'hi', 'en'];

export default { t, speechLang, supportedLanguages };
