"""What GharSet tells the user after a call, in their own language.

These sentences are written by us, and plain code picks one from the state of the task. No model
can make up a result here, and nothing a visitor said or typed is ever read aloud.
"""

from dataclasses import dataclass
from datetime import date, datetime

from app.household import DEMO_HELPERS, IN_DEVANAGARI, LISTENERS, Helper
from app.phrases import say_day, say_when
from app.task import Action, CallResult, Status, Task, next_backup, said_stop
from app.verdict import Outcome


@dataclass(frozen=True)
class Results:
    # What happened.
    confirmed: str
    declined: str
    unclear: str
    no_time: str
    offered: str
    not_reached: str
    no_more_calls: str
    # What we can do next. Always a question, and a plain yes to it can also be spoken.
    call_again: str
    call_backup: str
    accept: str
    nobody_left: str


# The endings are chosen so that they fit every name, for a woman and for a man.
RESULTS = {
    "Hindi": Results(
        confirmed="{name} का आना पक्का है, {when}।",
        declined="{name} का आना नहीं हो पाएगा।",
        unclear="{name} ने पक्की हां नहीं कही।",
        no_time="{name} ने हां कहा है, पर समय नहीं बताया।",
        offered="{name} ने {when} आने को कहा है।",
        not_reached="{name} से बात नहीं हो पाई।",
        no_more_calls="उन्होंने दोबारा फोन न करने को कहा है।",
        call_again="क्या मैं उन्हें एक बार फिर फोन करूं?",
        call_backup="क्या मैं {backup} को फोन करूं?",
        accept="क्या यह ठीक है?",
        nobody_left="अब फोन करने के लिए और कोई नहीं है।",
    ),
    "Marathi": Results(
        confirmed="{name} यांचं येणं पक्कं आहे, {when}.",
        declined="{name} यांना यायला जमणार नाही.",
        unclear="{name} यांनी पक्कं हो म्हटलं नाही.",
        no_time="{name} यांनी हो म्हटलं, पण वेळ सांगितली नाही.",
        offered="{name} यांनी {when} यायचं म्हटलं आहे.",
        not_reached="{name} यांच्याशी बोलणं झालं नाही.",
        no_more_calls="त्यांनी पुन्हा फोन करू नका असं सांगितलं आहे.",
        call_again="त्यांना पुन्हा एकदा फोन करू का?",
        call_backup="{backup} यांना फोन करू का?",
        accept="हे चालेल का?",
        nobody_left="आता फोन करायला दुसरं कोणी नाही.",
    ),
    "Kannada": Results(
        confirmed="{name} ಬರೋದು ಪಕ್ಕಾ, {when}.",
        declined="{name} ಅವರಿಗೆ ಬರೋಕೆ ಆಗಲ್ಲ.",
        unclear="{name} ಪಕ್ಕಾ ಹೌದು ಅಂತ ಹೇಳಲಿಲ್ಲ.",
        no_time="{name} ಹೌದು ಅಂದ್ರು, ಆದ್ರೆ ಸಮಯ ಹೇಳಲಿಲ್ಲ.",
        offered="{name} {when} ಬರೋದಾಗಿ ಹೇಳಿದ್ದಾರೆ.",
        not_reached="{name} ಜೊತೆ ಮಾತಾಡೋಕೆ ಆಗಲಿಲ್ಲ.",
        no_more_calls="ಮತ್ತೆ ಫೋನ್ ಮಾಡಬೇಡಿ ಅಂತ ಅವರು ಹೇಳಿದ್ದಾರೆ.",
        call_again="ಅವರಿಗೆ ಇನ್ನೊಂದು ಸಲ ಫೋನ್ ಮಾಡ್ಲಾ?",
        call_backup="{backup} ಅವರಿಗೆ ಫೋನ್ ಮಾಡ್ಲಾ?",
        accept="ಇದು ಸರಿನಾ?",
        nobody_left="ಫೋನ್ ಮಾಡೋಕೆ ಇನ್ನು ಬೇರೆ ಯಾರೂ ಇಲ್ಲ.",
    ),
    "Tamil": Results(
        confirmed="{name} வர்றது உறுதி, {when}.",
        declined="{name} அவங்களால வர முடியாது.",
        unclear="{name} உறுதியா சரின்னு சொல்லல.",
        no_time="{name} சரின்னு சொன்னாங்க, ஆனா நேரத்தை சொல்லல.",
        offered="{name} {when} வர்றதா சொல்லியிருக்காங்க.",
        not_reached="{name} கிட்ட பேச முடியல.",
        no_more_calls="திரும்ப ஃபோன் பண்ண வேண்டாம்னு சொல்லியிருக்காங்க.",
        call_again="அவங்களுக்கு இன்னொரு தடவை ஃபோன் பண்ணட்டுமா?",
        call_backup="அடுத்தது {backup}. ஃபோன் பண்ணட்டுமா?",
        accept="இது சரியா இருக்குமா?",
        nobody_left="ஃபோன் பண்ண வேற யாரும் இல்ல.",
    ),
    "Telugu": Results(
        confirmed="{name} గారు రావడం ఖాయం, {when}.",
        declined="{name} గారు రాలేరు.",
        unclear="{name} గారు కచ్చితంగా వస్తానని చెప్పలేదు.",
        no_time="{name} గారు సరే అన్నారు, కానీ టైమ్ చెప్పలేదు.",
        offered="{name} గారు {when} వస్తానని చెప్పారు.",
        not_reached="{name} గారితో మాట్లాడటం కుదరలేదు.",
        no_more_calls="మళ్ళీ ఫోన్ చేయొద్దని చెప్పారు.",
        call_again="వాళ్ళకి ఇంకోసారి ఫోన్ చేయమంటారా?",
        call_backup="{backup} గారికి ఫోన్ చేయమంటారా?",
        accept="ఇది సరేనా?",
        nobody_left="ఫోన్ చేయడానికి ఇంకెవరూ లేరు.",
    ),
    "Bengali": Results(
        confirmed="{name} {when} আসছেন, কথা পাকা।",
        declined="{name} আসতে পারবেন না।",
        unclear="{name} স্পষ্ট করে হ্যাঁ বলেননি।",
        no_time="{name} হ্যাঁ বলেছেন, কিন্তু সময়টা বলেননি।",
        offered="{name} {when} আসার কথা বলেছেন।",
        not_reached="{name}কে ফোনে পাওয়া যায়নি।",
        no_more_calls="উনি আর ফোন করতে বারণ করেছেন।",
        call_again="ওঁকে আরেকবার ফোন করব?",
        call_backup="{backup}কে ফোন করব?",
        accept="এটা ঠিক আছে?",
        nobody_left="ফোন করার মতো আর কেউ নেই।",
    ),
    "Gujarati": Results(
        confirmed="{name}નું આવવાનું પાકું છે, {when}.",
        declined="{name} નહીં આવી શકે.",
        unclear="{name} તરફથી પાકી હા નથી મળી.",
        no_time="{name} તરફથી હા મળી છે, પણ સમય નથી કહ્યો.",
        offered="{name} {when} આવવાનું કહે છે.",
        not_reached="{name} સાથે વાત ન થઈ શકી.",
        no_more_calls="એમણે ફરી ફોન કરવાની ના પાડી છે.",
        call_again="એમને ફરી એક વાર ફોન કરું?",
        call_backup="{backup}ને ફોન કરું?",
        accept="આ બરાબર છે?",
        nobody_left="હવે ફોન કરવા માટે બીજું કોઈ નથી.",
    ),
    "Malayalam": Results(
        confirmed="{name} വരുമെന്ന് ഉറപ്പായി, {when}.",
        declined="{name} വരാൻ പറ്റില്ലെന്ന് പറഞ്ഞു.",
        unclear="{name} ഉറപ്പിച്ച് ശരി പറഞ്ഞിട്ടില്ല.",
        no_time="{name} ശരി പറഞ്ഞു, പക്ഷേ സമയം പറഞ്ഞില്ല.",
        offered="{name} {when} വരാമെന്ന് പറഞ്ഞു.",
        not_reached="{name} ലൈനിൽ വന്നില്ല.",
        no_more_calls="ഇനി വിളിക്കരുതെന്ന് അവർ പറഞ്ഞു.",
        call_again="ഒരു തവണ കൂടി വിളിക്കട്ടെ?",
        call_backup="അടുത്തത് {backup} ആണ്. വിളിക്കട്ടെ?",
        accept="ഇത് മതിയോ?",
        nobody_left="വിളിക്കാൻ ഇനി വേറെ ആരുമില്ല.",
    ),
    "Punjabi": Results(
        confirmed="{name} ਦਾ ਆਉਣਾ ਪੱਕਾ ਹੈ, {when}।",
        declined="{name} ਦਾ ਆਉਣਾ ਨਹੀਂ ਹੋ ਸਕੇਗਾ।",
        unclear="{name} ਨੇ ਪੱਕੀ ਹਾਂ ਨਹੀਂ ਕੀਤੀ।",
        no_time="{name} ਨੇ ਹਾਂ ਕਹੀ ਹੈ, ਪਰ ਸਮਾਂ ਨਹੀਂ ਦੱਸਿਆ।",
        offered="{name} ਨੇ {when} ਆਉਣ ਲਈ ਕਿਹਾ ਹੈ।",
        not_reached="{name} ਨਾਲ ਗੱਲ ਨਹੀਂ ਹੋ ਸਕੀ।",
        no_more_calls="ਉਨ੍ਹਾਂ ਨੇ ਦੁਬਾਰਾ ਫ਼ੋਨ ਨਾ ਕਰਨ ਲਈ ਕਿਹਾ ਹੈ।",
        call_again="ਕੀ ਮੈਂ ਉਨ੍ਹਾਂ ਨੂੰ ਇੱਕ ਵਾਰ ਫਿਰ ਫ਼ੋਨ ਕਰਾਂ?",
        call_backup="ਕੀ ਮੈਂ {backup} ਨੂੰ ਫ਼ੋਨ ਕਰਾਂ?",
        accept="ਕੀ ਇਹ ਠੀਕ ਹੈ?",
        nobody_left="ਹੁਣ ਫ਼ੋਨ ਕਰਨ ਲਈ ਹੋਰ ਕੋਈ ਨਹੀਂ ਹੈ।",
    ),
    "Odia": Results(
        confirmed="{name} {when} ଆସିବେ, କଥା ପକ୍କା।",
        declined="{name} ଆସିପାରିବେ ନାହିଁ।",
        unclear="{name} ପକ୍କା ହଁ କହିନାହାନ୍ତି।",
        no_time="{name} ହଁ କହିଛନ୍ତି, କିନ୍ତୁ ସମୟ କହିନାହାନ୍ତି।",
        offered="{name} {when} ଆସିବେ ବୋଲି କହିଛନ୍ତି।",
        not_reached="{name}ଙ୍କ ସହ କଥା ହୋଇପାରିଲା ନାହିଁ।",
        no_more_calls="ସେ ଆଉ ଫୋନ ନକରିବାକୁ କହିଛନ୍ତି।",
        call_again="ତାଙ୍କୁ ଆଉ ଥରେ ଫୋନ କରିବି କି?",
        call_backup="{backup}ଙ୍କୁ ଫୋନ କରିବି କି?",
        accept="ଏହା ଠିକ ଅଛି କି?",
        nobody_left="ଫୋନ କରିବାକୁ ଆଉ କେହି ନାହାଁନ୍ତି।",
    ),
    "English": Results(
        confirmed="{name} is confirmed, {when}.",
        declined="{name} can't come.",
        unclear="{name} didn't give a clear yes.",
        no_time="{name} said yes, but didn't say the time.",
        offered="{name} can come {when}.",
        not_reached="I couldn't reach {name}.",
        no_more_calls="They asked me not to call again.",
        call_again="Should I call once more?",
        call_backup="Should I call {backup}?",
        accept="Is that OK?",
        nobody_left="There is no one else to call.",
    ),
}

# The helpers' names in every script.
NAMES = {
    "Hindi": IN_DEVANAGARI,
    "Marathi": IN_DEVANAGARI,
    "Kannada": {"h1": "ಸುನೀತಾ", "h2": "ರೇಖಾ", "h3": "ಲಕ್ಷ್ಮಿ", "h4": "ರಮೇಶ್"},
    "Tamil": {"h1": "சுனிதா", "h2": "ரேகா", "h3": "லட்சுமி", "h4": "ரமேஷ்"},
    "Telugu": {"h1": "సునీత", "h2": "రేఖ", "h3": "లక్ష్మి", "h4": "రమేష్"},
    "Bengali": {"h1": "সুনীতা", "h2": "রেখা", "h3": "লক্ষ্মী", "h4": "রমেশ"},
    "Gujarati": {"h1": "સુનીતા", "h2": "રેખા", "h3": "લક્ષ્મી", "h4": "રમેશ"},
    "Malayalam": {"h1": "സുനിത", "h2": "രേഖ", "h3": "ലക്ഷ്മി", "h4": "രമേഷ്"},
    "Punjabi": {"h1": "ਸੁਨੀਤਾ", "h2": "ਰੇਖਾ", "h3": "ਲਕਸ਼ਮੀ", "h4": "ਰਮੇਸ਼"},
    "Odia": {"h1": "ସୁନୀତା", "h2": "ରେଖା", "h3": "ଲକ୍ଷ୍ମୀ", "h4": "ରମେଶ"},
    "English": {helper.id: helper.name for helper in DEMO_HELPERS},
}


def results_of(task: Task, helpers: list[Helper], today: date) -> dict[str, str]:
    """The last call in one or two sentences, in every language. Empty if there is nothing to say
    yet, or if the user stopped."""
    if not task.calls or not task.calls[-1].ended_at:
        return {}
    if task.status in (Status.CALLING, Status.CANCELLED):
        return {}
    if task.calls[-1].result == CallResult.UNKNOWN:
        return {}  # Only on the screen. It must not sound like a result.
    if task.calls[-1].verdict and task.calls[-1].verdict.unchecked:
        return {}  # We don't know if they agreed, so we don't say that they didn't.
    return {language: _result(task, language, helpers, today) for language in LISTENERS}


def _name(helper: Helper, language: str) -> str:
    """In the letters of the language, if it is one of our made-up helpers."""
    return NAMES[language].get(helper.id, helper.name)


def _result(task: Task, language: str, helpers: list[Helper], today: date) -> str:
    lines = RESULTS[language]
    call = task.calls[-1]
    name, verdict = _name(call.helper, language), call.verdict
    if task.status == Status.CONFIRMED:
        return lines.confirmed.format(name=name, when=say_when(language, task.planned_for, today))

    # The first button is the one we ask about.
    action = task.options[0].action if task.options else None
    if verdict is None:
        said = [lines.not_reached.format(name=name)]
    elif verdict.outcome == Outcome.COUNTER_OFFER:
        when = say_day(language, verdict.offered_day, today)
        if verdict.offered_time:
            offer = datetime.combine(verdict.offered_day, verdict.offered_time)
            when = say_when(language, offer, today)
        said = [lines.offered.format(name=name, when=when)]
    else:
        line = lines.declined if verdict.outcome == Outcome.DECLINED else lines.unclear
        # The same as the headline: a shaky yes is told as no clear yes.
        if action == Action.ACCEPT_YES and not verdict.shaky:
            line = lines.no_time
        said = [line.format(name=name)]
    if said_stop(task, call.helper):
        said.append(lines.no_more_calls)

    offers = action == Action.ACCEPT_OFFER
    if action == Action.CALL_BACKUP:
        backup = _name(next_backup(task, helpers), language)
        said.append(lines.call_backup.format(backup=backup))
    elif action == Action.CALL_AGAIN or (offers and not verdict.settled):
        said.append(lines.call_again)
    elif offers or action == Action.ACCEPT_YES:
        said.append(lines.accept)
    else:
        said.append(lines.nobody_left)
    return " ".join(said)
