"""ScamLens Assistant: a local, scripted job-safety helper.

This is keyword-based intent matching with pre-written answers. It is not a
language model: it makes no network calls, never changes a model score, and
stores nothing. It answers in English or Hindi.
"""

import re

# Order matters: urgent "something already happened" topics are checked first.
INTENT_PATTERNS = (
    ("already_paid", r"\b(i|we)\b.{0,40}\b(paid|sent|transferred|lost)\b|\b(got|been|was)\s+(scammed|cheated|defrauded)\b|\breport(ing)?\b|\bcomplain(t)?\b|paise?\s+(bhej|de)\s*(diye?|diya)|धोखा हो|ठगी हो|पैसे? (भेज|दे) ?(दिए|दिया|चुक)|शिकायत|रिपोर्ट"),
    ("shared_data", r"\botp\b|\bpassword\b|\baadh?a+r\b|\bpan card\b|\bpassport\b|\bbank (account|details?)\b|\bcvv\b|\bupi pin\b|ओटीपी|पासवर्ड|आधार|पैन कार्ड|बैंक (खाता|विवरण|डिटेल)"),
    ("payment", r"\bfees?\b|\bdeposit\b|\bpay(ment|ing)?\b|\bmoney\b|\bcrypto|\bpaisa\b|\bpaise\b|शुल्क|फीस|फ़ीस|पैसे|पैसा|भुगतान|जमा राशि"),
    ("explain_result", r"\b(my|this|the|latest|last)\s+(result|score|analysis|prediction)\b|\bwhy\b.{0,30}\b(fraud|flag|score|risk)|\bexplain\b.{0,20}\b(result|score)|\bresult\b|\bscore\b|नतीज|परिणाम|स्कोर"),
    ("verify_company", r"\bverify\b|\b(real|genuine|legit(imate)?|fake)\s+(company|employer|recruiter)\b|\bcompany\b|\bemployer\b|कंपनी|नियोक्ता|सत्यापन|जाँच कैसे|जांच कैसे"),
    ("contact", r"\bwhatsapp\b|\btelegram\b|\bsignal\b|\be-?mail\b|\brecruiter\b|\bdomain\b|\blink\b|व्हाट्सएप|टेलीग्राम|ईमेल|भर्तीकर्ता|लिंक"),
    ("modes", r"\bmodes?\b|\bthreshold\b|\brecall\b|\bprecision\b|\bbalanced\b|मोड|सीमा|थ्रेशहोल्ड"),
    ("privacy", r"\bprivacy\b|\bprivate\b|\bstor(e|ed|age)\b|\bsave[ds]?\b|\bmy data\b|निजता|गोपनीय|डेटा"),
    ("model", r"\bmodel\b|\bhow\b.{0,20}\bwork|\baccura(te|cy)\b|\btrust\b|\bai\b|\bsvm\b|मॉडल|कैसे काम|सटीक|भरोसा"),
    ("language", r"\bhindi\b|\blanguage\b|\bhinglish\b|हिंदी|हिन्दी|भाषा"),
    ("warning_signs", r"\bscams?\b|\bfraud\b|\bfake\b|\bwarning\b|\bred flags?\b|\bsafe(ty)?\b|\bsuspicious\b|धोखाधड़ी|फर्जी|फ़र्ज़ी|नकली|चेतावनी|सुरक्षा|संदिग्ध"),
    ("greeting", r"^\s*(hi|hii+|hello|hey|namaste|help)\b|^\s*(नमस्ते|नमस्कार|हैलो|मदद)"),
)

SUGGESTED_TOPICS = ("warning_signs", "payment", "verify_company", "already_paid", "explain_result", "modes")

QUESTIONS = {
    "en": {
        "warning_signs": "What are common warning signs?",
        "payment": "A recruiter is asking for a fee",
        "verify_company": "How do I verify a company?",
        "already_paid": "I already paid. How do I report it?",
        "explain_result": "Explain my latest result",
        "modes": "What do the detection modes mean?",
    },
    "hi": {
        "warning_signs": "आम चेतावनी संकेत क्या हैं?",
        "payment": "भर्तीकर्ता फीस माँग रहा है",
        "verify_company": "कंपनी का सत्यापन कैसे करूँ?",
        "already_paid": "मैंने पैसे भेज दिए हैं। शिकायत कैसे करूँ?",
        "explain_result": "मेरा पिछला परिणाम समझाइए",
        "modes": "डिटेक्शन मोड का क्या मतलब है?",
    },
}

ANSWERS = {
    "en": {
        "greeting": "Hello. I am a scripted job-safety helper. Ask me about warning signs, fees, verifying a company, reporting fraud, detection modes, or your latest result.",
        "warning_signs": "Common warning signs:\n\n- Any fee or deposit before you start work\n- Pressure to act immediately\n- Guaranteed or unusually high pay for little work\n- A job offer without a real interview\n- Hiring only through messaging apps\n- Early requests for OTPs, bank details or identity documents\n\nOne sign is not proof of fraud, and having none does not prove a job is genuine.",
        "payment": "Do not pay. Treat any application, registration, training, equipment or security fee as a serious warning sign, even if you are told it is refundable. Stop, and confirm the opening through contact details you find yourself on the employer's official website.\n\nIf you have already paid, call 1930 or report at https://cybercrime.gov.in (India).",
        "already_paid": "Act quickly:\n\n1. Call your bank or payment app and ask them to block or dispute the payment.\n2. In India, call the cyber crime helpline 1930 and file a report at https://cybercrime.gov.in. Outside India, contact your local police or fraud reporting service.\n3. Keep screenshots, messages, phone numbers, UPI IDs and transaction references.\n4. Send no more money, including any fee offered to \"recover\" your funds.",
        "shared_data": "Never share an OTP, password, PIN or CVV with a recruiter. Share identity or bank documents only after you have verified the employer.\n\nIf you already shared them: change your passwords, call your bank, and watch your accounts. In India, call 1930 or report at https://cybercrime.gov.in if money or account access is at risk.",
        "verify_company": "To check an employer:\n\n- Find the official website yourself instead of using the recruiter's link\n- Confirm the opening on its careers page or by calling a published number\n- Check that the recruiter's email domain matches the official domain\n- For an Indian company, look up its registration on the Ministry of Corporate Affairs site, https://www.mca.gov.in\n\nRegistration alone does not prove an offer is genuine, because scammers can impersonate real companies. See the Company Guidance page.",
        "contact": "Check the full sender address, not just the display name. Free email services, look-alike domains and messaging-only hiring are reasons to verify further. Do not open unexpected links or install apps a recruiter sends. Contact the company through details you find yourself.",
        "modes": "Each detection mode applies its configured threshold to the same model probability. High recall is designed to flag more postings and can produce more false alarms. Precision focused is designed to flag fewer postings and can miss more fraud. Balanced is between those operating choices. Changing mode does not change the probability.",
        "model": "The detector is a text-only TF-IDF and Linear SVM model with sigmoid calibration, trained on the EMSCAD job-posting dataset. It estimates how similar a posting is to fraudulent examples in that data. It can be wrong in both directions and does not verify any company. I am separate from it and cannot change its score.",
        "privacy": "The app runs analysis and this chat in its own process, without calling an external AI service. Candidate chat history stores the question and scripted reply privately in the account database. Use Clear chat to delete saved exchanges or Sign out to end the session.",
        "language": "You can use this app in English or Hindi. The detection model was trained on English job postings, so do not rely on its score for Hindi or Hinglish text.",
        "no_result": "There is no analysis in this session yet. Open the job analysis page, run a posting, then ask me again.",
        "fallback": "I only answer a fixed set of job-safety topics, and I did not recognise that one. Try asking about warning signs, fees, verifying a company, reporting fraud, detection modes or your latest result.",
    },
    "hi": {
        "greeting": "नमस्ते। मैं पहले से लिखे उत्तरों वाला नौकरी-सुरक्षा सहायक हूँ। चेतावनी संकेत, फीस, कंपनी का सत्यापन, धोखाधड़ी की शिकायत, डिटेक्शन मोड या अपने पिछले परिणाम के बारे में पूछिए।",
        "warning_signs": "आम चेतावनी संकेत:\n\n- काम शुरू करने से पहले कोई भी फीस या जमा राशि\n- तुरंत फैसला लेने का दबाव\n- कम काम के लिए पक्की या असामान्य रूप से ज़्यादा कमाई\n- असली इंटरव्यू के बिना नौकरी का प्रस्ताव\n- केवल मैसेजिंग ऐप से भर्ती\n- शुरू में ही OTP, बैंक विवरण या पहचान पत्र माँगना\n\nएक संकेत धोखाधड़ी का प्रमाण नहीं है, और कोई संकेत न होना भी नौकरी के असली होने का प्रमाण नहीं है।",
        "payment": "पैसे न दें। आवेदन, पंजीकरण, प्रशिक्षण, उपकरण या सुरक्षा के नाम पर माँगी गई कोई भी फीस गंभीर चेतावनी है, चाहे उसे वापस करने की बात कही जाए। रुकें, और नियोक्ता की आधिकारिक वेबसाइट से खुद संपर्क विवरण लेकर नौकरी की पुष्टि करें।\n\nयदि पैसे दे चुके हैं, तो 1930 पर कॉल करें या https://cybercrime.gov.in पर शिकायत करें (भारत)।",
        "already_paid": "जल्दी कार्रवाई करें:\n\n1. अपने बैंक या पेमेंट ऐप को कॉल करके भुगतान रोकने या विवाद दर्ज करने को कहें।\n2. भारत में साइबर अपराध हेल्पलाइन 1930 पर कॉल करें और https://cybercrime.gov.in पर शिकायत दर्ज करें। भारत के बाहर स्थानीय पुलिस या धोखाधड़ी शिकायत सेवा से संपर्क करें।\n3. स्क्रीनशॉट, संदेश, फ़ोन नंबर, UPI ID और लेन-देन संख्या संभालकर रखें।\n4. और पैसे न भेजें, पैसा \"वापस दिलाने\" के नाम पर माँगी गई फीस भी नहीं।",
        "shared_data": "भर्तीकर्ता को कभी OTP, पासवर्ड, PIN या CVV न बताएँ। पहचान या बैंक के दस्तावेज़ नियोक्ता का सत्यापन करने के बाद ही दें।\n\nयदि दे चुके हैं: पासवर्ड बदलें, बैंक को कॉल करें और खातों पर नज़र रखें। भारत में पैसे या खाते को खतरा हो तो 1930 पर कॉल करें या https://cybercrime.gov.in पर शिकायत करें।",
        "verify_company": "नियोक्ता की जाँच के लिए:\n\n- भर्तीकर्ता के लिंक के बजाय आधिकारिक वेबसाइट खुद खोजें\n- करियर पेज पर या प्रकाशित फ़ोन नंबर पर नौकरी की पुष्टि करें\n- देखें कि भर्तीकर्ता के ईमेल का डोमेन आधिकारिक डोमेन से मिलता है\n- भारतीय कंपनी का पंजीकरण कॉर्पोरेट कार्य मंत्रालय की साइट https://www.mca.gov.in पर देखें\n\nकेवल पंजीकरण से प्रस्ताव असली साबित नहीं होता, क्योंकि ठग असली कंपनियों का नाम इस्तेमाल कर सकते हैं। कंपनी मार्गदर्शन पेज देखें।",
        "contact": "केवल भेजने वाले का नाम नहीं, पूरा ईमेल पता जाँचें। मुफ़्त ईमेल सेवा, मिलते-जुलते नकली डोमेन और सिर्फ़ मैसेज से भर्ती होने पर और जाँच करें। अचानक आए लिंक न खोलें और भर्तीकर्ता के भेजे ऐप इंस्टॉल न करें। कंपनी से उन्हीं विवरणों पर संपर्क करें जो आपने खुद खोजे हैं।",
        "modes": "हर डिटेक्शन मोड उसी मॉडल संभावना पर अपनी कॉन्फ़िगर सीमा लागू करता है। हाई रिकॉल अधिक पोस्टिंग फ़्लैग करने के लिए बनाया गया है और गलत चेतावनियाँ बढ़ा सकता है। प्रिसिजन फ़ोकस्ड कम पोस्टिंग फ़्लैग करता है और अधिक धोखाधड़ी छूट सकती है। बैलेंस्ड इन विकल्पों के बीच है। मोड बदलने से संभावना नहीं बदलती।",
        "model": "यह डिटेक्टर केवल टेक्स्ट पर चलने वाला TF-IDF और Linear SVM मॉडल है, जिस पर sigmoid कैलिब्रेशन है। इसे EMSCAD जॉब-पोस्टिंग डेटासेट पर प्रशिक्षित किया गया है। यह अनुमान लगाता है कि पोस्टिंग उस डेटा के धोखाधड़ी वाले उदाहरणों से कितनी मिलती है। यह दोनों तरफ़ गलत हो सकता है और किसी कंपनी का सत्यापन नहीं करता। मैं इससे अलग हूँ और इसका स्कोर नहीं बदल सकता।",
        "privacy": "विश्लेषण और यह चैट ऐप के अंदर ही चलते हैं, किसी बाहरी AI सेवा को कॉल नहीं किया जाता। उम्मीदवार की चैट का सवाल और तय जवाब खाते के डेटाबेस में निजी रूप से सेव होते हैं। सेव किए गए जवाब मिटाने के लिए चैट साफ़ करें या सत्र खत्म करने के लिए साइन आउट करें।",
        "language": "आप यह ऐप अंग्रेज़ी या हिंदी में चला सकते हैं। मॉडल अंग्रेज़ी जॉब पोस्टिंग पर प्रशिक्षित है, इसलिए हिंदी या हिंग्लिश टेक्स्ट के स्कोर पर भरोसा न करें।",
        "no_result": "इस सत्र में अभी कोई विश्लेषण नहीं है। जॉब विश्लेषण पेज पर कोई पोस्टिंग जाँचें, फिर मुझसे पूछें।",
        "fallback": "मैं नौकरी-सुरक्षा के केवल कुछ तय विषयों पर उत्तर देता हूँ, और यह प्रश्न पहचान नहीं पाया। चेतावनी संकेत, फीस, कंपनी सत्यापन, शिकायत, डिटेक्शन मोड या अपने पिछले परिणाम के बारे में पूछें।",
    },
}


def detect_intent(message: str) -> str:
    text = (message or "").lower().strip()
    # Exact suggested questions always resolve to their own topic.
    for questions in QUESTIONS.values():
        for intent, question in questions.items():
            if text == question.lower():
                return intent
    for intent, pattern in INTENT_PATTERNS:
        if re.search(pattern, text):
            return intent
    return "fallback"


def reply(message: str, language: str = "en", latest_result: dict | None = None, translate=str) -> str:
    """Return a scripted answer. ``translate`` localises stored English labels."""
    language = language if language in ANSWERS else "en"
    intent = detect_intent(message)
    if intent != "explain_result":
        answer = ANSWERS[language][intent]
        if intent == "modes" and latest_result:
            threshold = latest_result.get("threshold")
            if isinstance(threshold, (int, float)):
                mode = translate(latest_result.get("mode", ""))
                detail = (
                    f"Your latest analysis used {mode} with a threshold of {threshold:.3f}."
                    if language == "en" else
                    f"आपके पिछले विश्लेषण में {mode} मोड और {threshold:.3f} सीमा लागू हुई।"
                )
                answer = f"{answer}\n\n{detail}"
        return answer
    if not latest_result:
        return ANSWERS[language]["no_result"]
    lines = [
        (
            "Latest result: {prediction}. Fraud probability {probability:.1%}, threshold {threshold:.3f} ({mode})."
            if language == "en" else
            "पिछला परिणाम: {prediction}। धोखाधड़ी की संभावना {probability:.1%}, सीमा {threshold:.3f} ({mode})।"
        ).format(
            prediction=translate(latest_result.get("prediction", "Unavailable")),
            probability=float(latest_result.get("probability", 0.0)),
            threshold=float(latest_result.get("threshold", 0.0)),
            mode=translate(latest_result.get("mode", "Unavailable")),
        )
    ]
    indicators = latest_result.get("indicators") or []
    if indicators:
        lines.append("Separate rule-based indicators:" if language == "en" else "अलग नियम-आधारित संकेत:")
        lines.append("\n".join(f"- {translate(item)}" for item in indicators))
    lines.append(
        "The indicators did not produce the score, and I cannot tell which words drove it. This is an estimate, not proof."
        if language == "en" else
        "ये संकेत स्कोर नहीं बनाते, और मैं यह नहीं बता सकता कि किन शब्दों से स्कोर बना। यह अनुमान है, प्रमाण नहीं।"
    )
    return "\n\n".join(lines)
