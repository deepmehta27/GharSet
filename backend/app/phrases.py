"""What the caller says, in the helper's language. It always says it is an AI and who it is
calling for, and it asks for the time back so that a plain "haan" is rarely all we get."""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Phrases:
    ask: str
    # The second call to the same helper. Shorter, and it still says it is an AI.
    again: str
    # The day, the part of the day and the time, in the order this language says them.
    when: str
    near_days: tuple[str, str, str]
    weekdays: tuple[str, str, str, str, str, str, str]
    # Morning, afternoon, evening, night.
    periods: tuple[str, str, str, str]


PHRASES = {
    "Hindi": Phrases(
        again="{name} जी, {owner} जी की AI असिस्टेंट फिर से। {when} पक्का आना हो पाएगा? समय भी बता दीजिए।",
        ask=(
            "नमस्ते {name} जी। मैं {owner} जी की AI असिस्टेंट हूं। "
            "क्या {when} आपका आना हो पाएगा? जवाब में समय भी बता दीजिए।"
        ),
        when="{day} {period} {time} बजे",
        near_days=("आज", "कल", "परसों"),
        weekdays=("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"),
        periods=("सुबह", "दोपहर", "शाम", "रात"),
    ),
    "Marathi": Phrases(
        again="{name}, {owner} यांची AI असिस्टंट पुन्हा. {when} नक्की जमेल का? वेळही सांगा.",
        ask=(
            "नमस्कार {name}. मी {owner} यांची AI असिस्टंट बोलतेय. "
            "तुम्हाला {when} यायला जमेल का? उत्तरात वेळही सांगा."
        ),
        when="{day} {period} {time} वाजता",
        near_days=("आज", "उद्या", "परवा"),
        weekdays=("सोमवारी", "मंगळवारी", "बुधवारी", "गुरुवारी", "शुक्रवारी", "शनिवारी", "रविवारी"),
        periods=("सकाळी", "दुपारी", "संध्याकाळी", "रात्री"),
    ),
    "Kannada": Phrases(
        again="{name}, {owner} ಅವರ AI ಅಸಿಸ್ಟೆಂಟ್ ಮತ್ತೆ. {when} ಖಂಡಿತ ಬರೋಕೆ ಆಗುತ್ತಾ? ಸಮಯವನ್ನೂ ಹೇಳಿ.",
        ask=(
            "ನಮಸ್ಕಾರ {name}. ನಾನು {owner} ಅವರ AI ಅಸಿಸ್ಟೆಂಟ್. ನಿಮಗೆ {when} ಬರೋಕೆ ಆಗುತ್ತಾ? ಉತ್ತರದಲ್ಲಿ ಸಮಯವನ್ನೂ ಹೇಳಿ."
        ),
        when="{day} {period} {time} ಗಂಟೆಗೆ",
        near_days=("ಇವತ್ತು", "ನಾಳೆ", "ನಾಡಿದ್ದು"),
        weekdays=("ಸೋಮವಾರ", "ಮಂಗಳವಾರ", "ಬುಧವಾರ", "ಗುರುವಾರ", "ಶುಕ್ರವಾರ", "ಶನಿವಾರ", "ಭಾನುವಾರ"),
        periods=("ಬೆಳಿಗ್ಗೆ", "ಮಧ್ಯಾಹ್ನ", "ಸಂಜೆ", "ರಾತ್ರಿ"),
    ),
    "Tamil": Phrases(
        again="{name}, {owner} AI அசிஸ்டென்ட் மறுபடியும். {when} கண்டிப்பா வர முடியுமா? நேரத்தையும் சொல்லுங்க.",
        ask=(
            "வணக்கம் {name}. நான் {owner} அவங்களோட AI அசிஸ்டென்ட். "
            "{when} உங்களால வர முடியுமா? பதில்ல நேரத்தையும் சொல்லுங்க."
        ),
        when="{day} {period} {time} மணிக்கு",
        near_days=("இன்னைக்கு", "நாளைக்கு", "நாளன்னைக்கு"),
        weekdays=(
            "திங்கட்கிழமை",
            "செவ்வாய்க்கிழமை",
            "புதன்கிழமை",
            "வியாழக்கிழமை",
            "வெள்ளிக்கிழமை",
            "சனிக்கிழமை",
            "ஞாயிற்றுக்கிழமை",
        ),
        periods=("காலையில", "மதியம்", "சாயங்காலம்", "ராத்திரி"),
    ),
    "Telugu": Phrases(
        again="{name} గారు, {owner} గారి AI అసిస్టెంట్ మళ్ళీ. {when} తప్పకుండా రాగలరా? టైమ్ కూడా చెప్పండి.",
        ask=("నమస్కారం {name} గారు. నేను {owner} గారి AI అసిస్టెంట్ ని. {when} మీరు రాగలరా? జవాబులో టైమ్ కూడా చెప్పండి."),
        when="{day} {period} {time} గంటలకు",
        near_days=("ఈరోజు", "రేపు", "ఎల్లుండి"),
        weekdays=(
            "సోమవారం",
            "మంగళవారం",
            "బుధవారం",
            "గురువారం",
            "శుక్రవారం",
            "శనివారం",
            "ఆదివారం",
        ),
        periods=("ఉదయం", "మధ్యాహ్నం", "సాయంత్రం", "రాత్రి"),
    ),
    "Bengali": Phrases(
        again="{name}, {owner}-র AI অ্যাসিস্ট্যান্ট আবার। {when} ঠিক আসতে পারবেন? সময়টাও বলবেন।",
        ask=(
            "নমস্কার {name}। আমি {owner}-র AI অ্যাসিস্ট্যান্ট। "
            "আপনি কি {when} আসতে পারবেন? উত্তরে সময়টাও বলে দেবেন।"
        ),
        when="{day} {period} {time}টায়",
        near_days=("আজ", "কাল", "পরশু"),
        weekdays=("সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"),
        periods=("সকাল", "দুপুর", "বিকেল", "রাত"),
    ),
    "Gujarati": Phrases(
        again="{name}, {owner} ની AI આસિસ્ટન્ટ ફરીથી. {when} પાકું આવી શકશો? સમય પણ કહેજો.",
        ask=("નમસ્તે {name}. હું {owner} ની AI આસિસ્ટન્ટ છું. {when} તમે આવી શકશો? જવાબમાં સમય પણ કહેજો."),
        when="{day} {period} {time} વાગ્યે",
        near_days=("આજે", "કાલે", "પરમદિવસે"),
        weekdays=("સોમવારે", "મંગળવારે", "બુધવારે", "ગુરુવારે", "શુક્રવારે", "શનિવારે", "રવિવારે"),
        periods=("સવારે", "બપોરે", "સાંજે", "રાત્રે"),
    ),
    "Malayalam": Phrases(
        again="{name}, {owner} യുടെ AI അസിസ്റ്റന്റ് വീണ്ടും. {when} ഉറപ്പായും വരാൻ പറ്റുമോ? സമയവും പറയണേ.",
        ask=(
            "നമസ്കാരം {name}. ഞാൻ {owner} യുടെ AI അസിസ്റ്റന്റ് ആണ്. {when} വരാൻ പറ്റുമോ? മറുപടിയിൽ സമയവും പറയണേ."
        ),
        when="{day} {period} {time} മണിക്ക്",
        near_days=("ഇന്ന്", "നാളെ", "മറ്റന്നാൾ"),
        weekdays=(
            "തിങ്കളാഴ്ച",
            "ചൊവ്വാഴ്ച",
            "ബുധനാഴ്ച",
            "വ്യാഴാഴ്ച",
            "വെള്ളിയാഴ്ച",
            "ശനിയാഴ്ച",
            "ഞായറാഴ്ച",
        ),
        periods=("രാവിലെ", "ഉച്ചയ്ക്ക്", "വൈകുന്നേരം", "രാത്രി"),
    ),
    "Punjabi": Phrases(
        again="{name} ਜੀ, {owner} ਜੀ ਦਾ AI ਅਸਿਸਟੈਂਟ ਫਿਰ ਤੋਂ। {when} ਪੱਕਾ ਆ ਸਕੋਗੇ? ਸਮਾਂ ਵੀ ਦੱਸ ਦਿਓ।",
        ask=(
            "ਸਤ ਸ੍ਰੀ ਅਕਾਲ {name} ਜੀ। ਮੈਂ {owner} ਜੀ ਦਾ AI ਅਸਿਸਟੈਂਟ ਹਾਂ। "
            "ਕੀ ਤੁਸੀਂ {when} ਆ ਸਕੋਗੇ? ਜਵਾਬ ਵਿੱਚ ਸਮਾਂ ਵੀ ਦੱਸ ਦਿਓ।"
        ),
        when="{day} {period} {time} ਵਜੇ",
        near_days=("ਅੱਜ", "ਕੱਲ੍ਹ", "ਪਰਸੋਂ"),
        weekdays=("ਸੋਮਵਾਰ", "ਮੰਗਲਵਾਰ", "ਬੁੱਧਵਾਰ", "ਵੀਰਵਾਰ", "ਸ਼ੁੱਕਰਵਾਰ", "ਸ਼ਨੀਵਾਰ", "ਐਤਵਾਰ"),
        periods=("ਸਵੇਰੇ", "ਦੁਪਹਿਰ", "ਸ਼ਾਮ", "ਰਾਤ"),
    ),
    "Odia": Phrases(
        again="{name}, {owner} ଙ୍କ AI ଆସିଷ୍ଟାଣ୍ଟ ପୁଣି। {when} ନିଶ୍ଚୟ ଆସିପାରିବେ କି? ସମୟ ବି କହିବେ।",
        ask=("ନମସ୍କାର {name}। ମୁଁ {owner} ଙ୍କ AI ଆସିଷ୍ଟାଣ୍ଟ। ଆପଣ {when} ଆସିପାରିବେ କି? ଉତ୍ତରରେ ସମୟ ବି କହିଦେବେ।"),
        when="{day} {period} {time}ଟାରେ",
        near_days=("ଆଜି", "କାଲି", "ପଅରଦିନ"),
        weekdays=("ସୋମବାର", "ମଙ୍ଗଳବାର", "ବୁଧବାର", "ଗୁରୁବାର", "ଶୁକ୍ରବାର", "ଶନିବାର", "ରବିବାର"),
        periods=("ସକାଳ", "ଦିନ", "ସନ୍ଧ୍ୟା", "ରାତି"),
    ),
    "English": Phrases(
        again="{name}, {owner}'s AI assistant again. Can you definitely come {when}? Please say the time.",
        ask=(
            "Hello {name}. I'm {owner}'s AI assistant. "
            "Can you come {when}? Please say the time in your answer."
        ),
        when="{day} at {time} {period}",
        near_days=("today", "tomorrow", "the day after tomorrow"),
        weekdays=(
            "on Monday",
            "on Tuesday",
            "on Wednesday",
            "on Thursday",
            "on Friday",
            "on Saturday",
            "on Sunday",
        ),
        periods=("in the morning", "in the afternoon", "in the evening", "at night"),
    ),
}


def say_clock(when: datetime) -> str:
    """18:30 becomes "6:30". Each language adds its own word around it."""
    hour = when.hour % 12 or 12
    return f"{hour}:{when.minute:02}" if when.minute else str(hour)


def say_day(language: str, day: date, today: date) -> str:
    words, days_ahead = PHRASES[language], (day - today).days
    return words.near_days[days_ahead] if 0 <= days_ahead < 3 else words.weekdays[day.weekday()]


def say_when(language: str, when: datetime, today: date) -> str:
    if 4 <= when.hour < 12:
        period = 0
    elif 12 <= when.hour < 16:
        period = 1
    else:
        period = 2 if 16 <= when.hour < 20 else 3
    words = PHRASES[language]
    return words.when.format(
        day=say_day(language, when.date(), today),
        period=words.periods[period],
        time=say_clock(when),
    )


def opening_line(
    language: str, name: str, owner: str, when: datetime, today: date, again: bool = False
) -> str:
    words = PHRASES[language]
    ask = words.again if again else words.ask
    return ask.format(name=name, owner=owner, when=say_when(language, when, today))
