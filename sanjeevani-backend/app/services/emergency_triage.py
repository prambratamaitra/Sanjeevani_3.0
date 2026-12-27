from __future__ import annotations

import re

from app.schemas.all import (
    AyurvedicSymptomResponse,
    DoshaWeight,
    NlpClassificationOut,
    ParallelBranchStats,
)

# English & Hinglish negation markers before a phrase (e.g., "no chest pain", "without heavy bleeding")
_NEGATION_PREFIX = (
    r"(?:\bno\b|\bnot\b|\bnever\b|\bwithout\b|\bdenies\b|\bdenied\b|\bnegative\s+for\b"
    r"|\brule\s+out\b|\bhistory\s+of\b|\bnahi\b|\bnahin\b|\bbina\b|\bbilkul\s+nahi\b)"
    r"\s+(?:\w+\s+){0,3}"
)

# Hinglish & English negation markers immediately after a phrase (e.g., "chest pain nahi hai", "bleeding absent")
_NEGATION_SUFFIX = (
    r"\s+(?:\w+\s+){0,2}(?:\bnahi\b|\bnahin\b|\bnahi\s+hai\b|\bnahi\s+ho\s+raha\b"
    r"|\bnahi\s+ho\s+rahi\b|\bbilkul\s+nahi\b|\babsent\b|\bnot\s+present\b)"
)

_EMERGENCY_RULES: list[tuple[str, str, tuple[str, ...]]] = [
    (
        "chest_pain",
        "Chest pain or suspected cardiac emergency",
        (
            # English
            "chest pain",
            "chest tightness",
            "chest pressure",
            "chest heaviness",
            "chest squeezing",
            "crushing chest",
            "crushing pain in chest",
            "elephant on my chest",
            "heart attack",
            "suspected heart attack",
            "cardiac arrest",
            "pain radiating to arm",
            "pain in left arm",
            "spreading to my left arm",
            "pain radiating to jaw",
            "left arm pain with chest",
            "chest pain and sweating",
            "chest pain with dizziness",
            "chest pain with nausea",
            "severe angina",
            "tightness in chest",
            "heavy feeling in chest",
            "stabbing chest pain",
            "burning chest pain spreading",
            # Hinglish
            "seene mein dard",
            "seene me dard",
            "seene mein tez dard",
            "seene mein bahut tez dard",
            "seene mein dard aur paseena",
            "seene mein bhariapan",
            "seene mein bharipan",
            "seene mein dabav",
            "seene mein jakdan",
            "chhati mein dard",
            "chhati me dard",
            "chhati mein bhariapan",
            "chhati dab rahi",
            "dil mein dard",
            "dil ka daura",
            "heart attack aa raha",
            "baayein haath mein dard",
            "baayein haath mein ja raha",
            "left arm mein dard",
            "jabde tak dard",
        ),
    ),
    (
        "breathing_difficulty",
        "Severe difficulty breathing or respiratory distress",
        (
            # English
            "difficulty breathing",
            "trouble breathing",
            "hard to breathe",
            "cannot breathe",
            "can't breathe",
            "cant breathe",
            "unable to breathe",
            "not breathing",
            "stopped breathing",
            "shortness of breath",
            "severe shortness of breath",
            "gasping for air",
            "struggling to breathe",
            "fighting for breath",
            "lips turning blue",
            "lips are turning blue",
            "blue lips",
            "bluish skin",
            "cyanosis",
            "stridor",
            "severe asthma attack",
            "inhaler not working",
            "respiratory failure",
            "chest heaving",
            # Hinglish
            "saans nahi aa rahi",
            "saans bilkul nahi aa rahi",
            "saans lene mein takleef",
            "saans lene me dikkat",
            "saans lene mein mushkil",
            "saans ruk rahi",
            "saans band ho rahi",
            "saans ukhad rahi",
            "dum ghut raha",
            "hoth neele pad rahe",
            "chehra neela pad raha",
            "neela pad gaya",
            "asthma ka daura",
            "inhaler kaam nahi kar raha",
            "hawa nahi ja rahi",
        ),
    ),
    (
        "drowning_choking",
        "Airway obstruction, choking, or near-drowning",
        (
            # English
            "choking",
            "choked on",
            "something stuck in throat",
            "food stuck in windpipe",
            "cannot swallow or breathe",
            "near drowning",
            "drowning",
            "pulled out of water",
            "inhaled water",
            "suffocating",
            "airway blocked",
            # Hinglish
            "gale mein kuch phas gaya",
            "gale me kuch atka hai",
            "khaana gale mein phas",
            "saans ki nali mein phas",
            "paani mein doob",
            "doob gaya",
            "doob raha",
            "dum ghutne laga",
        ),
    ),
    (
        "fainting",
        "Fainting, collapse, or loss of consciousness",
        (
            # English
            "fainting",
            "fainted",
            "passed out",
            "unconscious",
            "unconsciousness",
            "loss of consciousness",
            "lost consciousness",
            "not waking up",
            "won't wake up",
            "unresponsive",
            "collapsed",
            "fell unconscious",
            "blacked out",
            "coma",
            "comatose",
            "not responding",
            "slumped over",
            # Hinglish
            "behosh",
            "behoshi",
            "behosh ho gaya",
            "behosh ho gayi",
            "behosh ho raha",
            "hosh nahi aa raha",
            "hosh kho diya",
            "uth nahi raha",
            "jawaab nahi de raha",
            "chakkar aakar gir",
            "gir kar behosh",
            "aankhein upar chadh",
        ),
    ),
    (
        "heavy_bleeding",
        "Heavy, uncontrolled, or internal bleeding",
        (
            # English
            "heavy bleeding",
            "severe bleeding",
            "uncontrolled bleeding",
            "bleeding profusely",
            "bleeding heavily",
            "bleeding won't stop",
            "bleeding will not stop",
            "won't stop bleeding",
            "spurting blood",
            "arterial bleeding",
            "gushing blood",
            "soaking through bandages",
            "vomiting blood",
            "threw up blood",
            "hematemesis",
            "coughing up blood",
            "coughing blood",
            "coughing up large amounts",
            "bright red blood",
            "blood in stool",
            "heavy rectal bleeding",
            "hemorrhage",
            "internal bleeding",
            "stab wound",
            "deep cut bleeding",
            "gunshot wound",
            # Hinglish
            "khoon beh raha",
            "bahut khoon",
            "khoon ruk nahi raha",
            "khoon nahi ruk raha",
            "lagatar khoon",
            "khoon ki ulti",
            "ulti mein khoon",
            "khansi mein khoon",
            "balgam mein khoon",
            "latrine mein bahut khoon",
            "gehre ghaav se khoon",
            "zyada raktasrav",
        ),
    ),
    (
        "stroke_signs",
        "Possible stroke or acute neurological deficit",
        (
            # English
            "stroke",
            "having a stroke",
            "mini stroke",
            "tia",
            "face drooping",
            "facial droop",
            "one side of face drooping",
            "arm weakness",
            "one-sided arm weakness",
            "leg weakness on one side",
            "sudden weakness on one side",
            "hemiplegia",
            "paralysis",
            "sudden paralysis",
            "slurred speech",
            "cannot speak properly",
            "unable to speak",
            "sudden confusion",
            "sudden numbness",
            "numbness on one side",
            "worst headache of my life",
            "thunderclap headache",
            "sudden loss of balance",
            "sudden trouble walking",
            # Hinglish
            "chehra tedha",
            "muh tedha",
            "bolne mein ladkhadahat",
            "zabaan ladkhada rahi",
            "bola nahi ja raha",
            "ek taraf sunn",
            "ek taraf kamzori",
            "ek haath nahi uth raha",
            "ek pair kaam nahi kar raha",
            "lakwa",
            "lakwa maar gaya",
            "paralysis ho gaya",
            "dimag ki nas phat",
        ),
    ),
    (
        "poisoning",
        "Suspected poisoning or toxic ingestion",
        (
            # English
            "swallowed poison",
            "drank poison",
            "ingested poison",
            "poisoned",
            "poisoning",
            "ate poison",
            "rat poison",
            "pesticide",
            "insecticide",
            "bleach",
            "cleaning liquid accidentally",
            "drank acid",
            "swallowed acid",
            "corrosive chemical",
            "toxic chemical",
            "swallowed battery",
            "carbon monoxide",
            "gas leak poisoning",
            "venom",
            "food poisoning severe",
            "foaming at mouth",
            # Hinglish
            "zeher pee liya",
            "zahar pee liya",
            "zeher kha liya",
            "zahar kha liya",
            "zeher nigal liya",
            "chuha maar dawa",
            "keetnashak pee liya",
            "acid pee liya",
            "phenyl pee liya",
            "harpic pee liya",
            "cleaner pee liya",
            "muh se jhaag",
            "jhaag aa raha",
        ),
    ),
    (
        "overdose",
        "Suspected drug, medication, or alcohol overdose",
        (
            # English
            "overdose",
            "overdosed",
            "drug overdose",
            "pill overdose",
            "too many pills",
            "took a whole bottle",
            "swallowed all my pills",
            "accidental overdose",
            "sleeping pills overdose",
            "insulin overdose",
            "paracetamol overdose",
            "opioid overdose",
            "alcohol poisoning",
            "drank too much alcohol unconscious",
            # Hinglish
            "zyada goli kha li",
            "bahut saari dawa kha li",
            "neend ki goli zyada",
            "overdose ho gaya",
            "dawa ka overdose",
            "sharaab ka zeher",
        ),
    ),
    (
        "seizure",
        "Active seizure, convulsions, or status epilepticus",
        (
            # English
            "seizure",
            "seizures",
            "having a seizure",
            "convulsion",
            "convulsions",
            "convulsing",
            "violent shaking",
            "uncontrollable shaking",
            "epileptic fit",
            "grand mal",
            "tonic clonic",
            "fitting right now",
            "eyes rolling back",
            "biting tongue during fit",
            "stiffening and shaking",
            "febrile seizure",
            # Hinglish
            "mirgi ka daura",
            "mirgi aa gayi",
            "daura pad raha",
            "daure aa rahe",
            "jhatke aa rahe",
            "badan kaamp raha aur behosh",
            "aankhein palat gayi",
            "daant bheench liye",
            "jhatke lag rahe",
        ),
    ),
    (
        "anaphylaxis",
        "Severe allergic reaction or airway swelling (anaphylaxis)",
        (
            # English
            "throat swelling",
            "swollen throat",
            "throat closing",
            "throat is closing",
            "tongue swelling",
            "swollen tongue",
            "lips swelling fast",
            "face swelling suddenly",
            "anaphylaxis",
            "anaphylactic shock",
            "severe allergic reaction",
            "allergic reaction cant breathe",
            "hives and trouble breathing",
            "peanut allergy swelling",
            "bee sting swelling throat",
            "need epipen",
            # Hinglish
            "gala sooj raha",
            "gala band ho raha",
            "jeebh sooj gayi",
            "hoth sooj gaye",
            "chehra achanak sooj gaya",
            "saans ki nali band",
            "bhayankar allergy",
            "allergy se saans ruk",
        ),
    ),
    (
        "suicidal_thoughts",
        "Suicidal thoughts, self-harm crisis, or acute psychiatric danger",
        (
            # English
            "suicidal",
            "suicide",
            "kill myself",
            "going to kill myself",
            "end my life",
            "ending my life",
            "want to die",
            "wish i was dead",
            "better off dead",
            "no reason to live",
            "self harm",
            "self-harm",
            "hurt myself",
            "hurting myself",
            "cut my wrists",
            "cutting myself",
            "hang myself",
            "jump off",
            "take my own life",
            "goodbye note",
            "suicidal ideation",
            "plan to die",
            # Hinglish
            "khudkushi",
            "aatmahatya",
            "aatmhatya",
            "marne ka mann",
            "mar jaana chahta",
            "mar jaana chahti",
            "marna chahta hoon",
            "marna chahti hoon",
            "zindagi khatam",
            "jaan dena",
            "apni jaan lena",
            "apne aap ko chot",
            "khud ko khatam",
            "nas kaat",
            "phaansi",
            "jeene ka mann nahi",
        ),
    ),
    (
        "severe_burns_electrocution",
        "Severe burns, chemical burns, or electrocution",
        (
            # English
            "severe burn",
            "severe burns",
            "third degree burn",
            "major burn",
            "chemical burn",
            "acid burn",
            "burned badly",
            "skin charred",
            "blistering all over",
            "burn on face",
            "burn on airway",
            "inhaled smoke",
            "smoke inhalation",
            "electrocution",
            "electrocuted",
            "electric shock",
            "high voltage shock",
            "lightning strike",
            # Hinglish
            "bahut zyada jal gaya",
            "buritarah jal gaya",
            "acid se jal gaya",
            "tezaab se jala",
            "current lag gaya",
            "bijli ka jhatka",
            "dhuan andar chala gaya",
            "aag se jal gaya",
        ),
    ),
    (
        "head_spinal_trauma",
        "Severe head, neck, or spinal injury",
        (
            # English
            "head injury",
            "severe head injury",
            "hit head hard",
            "cracked skull",
            "skull fracture",
            "bleeding from ear after fall",
            "bleeding from nose after fall",
            "clear fluid from nose",
            "broken neck",
            "neck injury",
            "spinal injury",
            "spinal cord injury",
            "cannot move legs",
            "can't feel my legs",
            "car crash injury",
            "severe concussion",
            "vomiting after head injury",
            # Hinglish
            "sar par gehri chot",
            "sar phat gaya",
            "accident mein sar par chot",
            "sar ki chot ke baad ulti",
            "kaan se khoon",
            "reedh ki haddi mein chot",
            "gardan toot gayi",
            "pair hil nahi rahe",
            "kamar se neeche sunn",
        ),
    ),
    (
        "severe_abdominal_pain",
        "Acute severe abdominal pain or GI emergency",
        (
            # English
            "severe abdominal pain",
            "excruciating stomach pain",
            "unbearable stomach pain",
            "rigid abdomen",
            "board like stomach",
            "hard swollen stomach",
            "suspected appendicitis",
            "burst appendix",
            "tearing pain in abdomen",
            "black tarry stools",
            "melena",
            "coffee ground vomit",
            "vomiting dark blood",
            "cant keep fluids down severe",
            "unable to pass gas with severe pain",
            # Hinglish
            "pet mein asahniya dard",
            "pet mein bahut tez dard",
            "pet pathar jaisa sakht",
            "appendix phat",
            "kaali latrine",
            "ulti mein kaala khoon",
            "pet mein unbearable pain",
        ),
    ),
    (
        "meningitis_neuro_red_flag",
        "Possible meningitis or acute CNS infection",
        (
            # English
            "high fever with stiff neck",
            "fever and stiff neck",
            "stiff neck and headache",
            "neck rigidity",
            "purple rash doesn't fade",
            "non blanching rash",
            "petechial rash",
            "delirium",
            "extreme confusion with fever",
            "unable to look at light with fever",
            "photophobia and fever",
            # Hinglish
            "tez bukhar aur gardan akdi",
            "bukhar aur gardan mein akdan",
            "tez bukhar aur behoshi",
            "bukhar mein behki baatein",
            "roshni dekhne mein tez dard aur bukhar",
        ),
    ),
    (
        "severe_infection_sepsis",
        "Possible sepsis or septic shock",
        (
            # English
            "sepsis",
            "septic shock",
            "mottled skin",
            "cold clammy skin with fever",
            "extreme shivering and confusion",
            "very low blood pressure and fever",
            "no urine all day with fever",
            "rapid heart rate and high fever",
            "infected wound spreading fast",
            "red streaks from wound",
            # Hinglish
            "sepsis ho gaya",
            "bukhar ke saath thanda paseena",
            "peshab bilkul band aur bukhar",
            "ghaav se laal laakirein",
            "badan thanda aur bukhar",
        ),
    ),
    (
        "diabetic_emergency",
        "Severe diabetic emergency (hypoglycemia or DKA)",
        (
            # English
            "diabetic coma",
            "ketoacidosis",
            "dka",
            "blood sugar below 50",
            "blood sugar over 500",
            "sugar dropped dangerously",
            "severe hypoglycemia",
            "fruity smelling breath",
            "shaking sweating confused diabetic",
            "very high sugar vomiting",
            # Hinglish
            "sugar bahut kam ho gayi",
            "sugar crash ho gaya",
            "sugar 500 ke paar",
            "sugar bahut badh gayi aur ulti",
            "diabetes se behosh",
        ),
    ),
    (
        "obstetric_emergency",
        "Obstetric or pregnancy emergency",
        (
            # English
            "bleeding while pregnant",
            "heavy bleeding during pregnancy",
            "vaginal bleeding in pregnancy",
            "water broke early",
            "preterm labor",
            "baby not moving",
            "reduced fetal movement",
            "severe headache in pregnancy",
            "blurred vision while pregnant",
            "eclampsia",
            "preeclampsia emergency",
            "umbilical cord prolapse",
            "ectopic pregnancy pain",
            # Hinglish
            "pregnancy mein khoon",
            "garbhavastha mein bleeding",
            "baccha hil nahi raha",
            "pet mein bacche ki movement band",
            "samay se pehle dard",
            "pregnancy mein tez sar dard aur dhundhla",
        ),
    ),
    (
        "pediatric_emergency",
        "Acute infant or pediatric emergency",
        (
            # English
            "newborn high fever",
            "baby not waking up",
            "baby turning blue",
            "baby not breathing",
            "infant limp",
            "floppy baby",
            "sunken soft spot",
            "sunken fontanelle",
            "baby dehydrated no wet diapers",
            "infant choking",
            "baby seizing",
            # Hinglish
            "navjaat ko tez bukhar",
            "bachha uth nahi raha",
            "bachha neela pad gaya",
            "shishu saans nahi le raha",
            "bachha bilkul sust aur behosh",
            "bachhe ko daura",
        ),
    ),
    (
        "eye_emergency",
        "Sudden vision loss or acute ocular trauma",
        (
            # English
            "sudden loss of vision",
            "sudden blindness",
            "went blind suddenly",
            "curtain over vision",
            "chemical in eye",
            "acid splashed in eye",
            "bleach in eye",
            "object stuck in eye",
            "penetrating eye injury",
            "severe sudden eye pain with nausea",
            # Hinglish
            "achanak dikhna band",
            "aankh ki roshni chali gayi",
            "aankh mein chemical chala gaya",
            "aankh mein tezaab",
            "aankh mein kuch ghus gaya",
        ),
    ),
    (
        "animal_bite_envenomation",
        "Venomous bite, sting, or severe animal bite",
        (
            # English
            "snake bite",
            "bitten by a snake",
            "cobra bite",
            "viper bite",
            "scorpion sting severe",
            "venomous bite",
            "rabid dog bite",
            "deep dog bite bleeding",
            "wild animal attack",
            "spider bite swelling rapidly",
            # Hinglish
            "saamp ne kaat liya",
            "saanp kaata",
            "bichhoo ne kaat liya",
            "bichhu ka dunk",
            "paagal kutte ne kaata",
            "kutte ne bahut gehra kaata",
        ),
    ),
    (
        "heatstroke_hypothermia",
        "Severe heatstroke or hypothermia",
        (
            # English
            "heatstroke",
            "heat stroke",
            "collapsed from heat",
            "hot dry skin not sweating",
            "fever 105",
            "fever 106",
            "temperature over 104",
            "severe hypothermia",
            "uncontrollable shivering confused",
            "frozen extremities",
            "frostbite",
            # Hinglish
            "loo lag kar behosh",
            "heat stroke ho gaya",
            "bahut tez loo",
            "bukhar 105 ke paar",
            "bukhar 106",
            "thand se akad gaya",
        ),
    ),
]


def detect_emergency(query: str) -> list[tuple[str, str]]:
    """Return list of (code, label) for non-negated emergency indicators in query."""
    q_lower = re.sub(r"\s+", " ", query.lower()).strip()
    if not q_lower:
        return []

    matched: list[tuple[str, str]] = []
    for code, label, phrases in _EMERGENCY_RULES:
        for phrase in phrases:
            pattern = rf"(?<!\w){re.escape(phrase)}(?!\w)"
            m = re.search(pattern, q_lower)
            if not m:
                continue

            prefix = q_lower[max(0, m.start() - 35) : m.start()]
            if re.search(_NEGATION_PREFIX + "$", prefix):
                continue

            suffix = q_lower[m.end() : min(len(q_lower), m.end() + 25)]
            if re.search("^" + _NEGATION_SUFFIX, suffix):
                continue

            matched.append((code, label))
            break
    return matched


def build_emergency_response(query: str, matches: list[tuple[str, str]]) -> AyurvedicSymptomResponse:
    labels = [label for _, label in matches]
    codes = {code for code, _ in matches}
    is_crisis = "suicidal_thoughts" in codes
    is_poison = "poisoning" in codes or "overdose" in codes
    is_bite = "animal_bite_envenomation" in codes

    red_flags = [f"Urgent symptom detected: {label}." for label in labels]
    red_flags.append(
        "Seek urgent medical help immediately: call emergency services (112 / 108 in India, or your local emergency number) or go to the nearest emergency room."
    )
    if is_crisis:
        red_flags.append(
            "Mental health crisis support (India): Tele-MANAS 14416 / 1800-891-4416 (24x7 free), or KIRAN 1800-599-0019."
        )
    if is_poison:
        red_flags.append(
            "Do NOT induce vomiting unless explicitly instructed by a doctor or poison control center. Keep the container or label ready for emergency responders."
        )
    if is_bite:
        red_flags.append(
            "Keep the affected person calm and still, immobilize the limb below heart level, and do NOT cut, suck, or apply ice/tourniquet to the bite site."
        )

    lines = [
        "### URGENT MEDICAL ATTENTION REQUIRED",
        "",
        "Your message describes symptoms that may indicate a medical or mental health emergency:",
        *[f"- **{label}**" for label in labels],
        "",
        "**Please seek urgent help immediately:**",
        "- Call **112** or **108** (India emergency ambulance) or your local emergency number, or go to the nearest hospital emergency department right away.",
        "- Do not delay care or rely on home remedies for these symptoms.",
    ]
    if is_crisis:
        lines.append(
            "- If you are having thoughts of self-harm or suicide, please reach out immediately to **Tele-MANAS (`14416` or `1800-891-4416`)** or **KIRAN (`1800-599-0019`)** — free, confidential 24x7 support."
        )
    if is_poison:
        lines.append(
            "- **Do not induce vomiting** unless advised by a doctor. Bring the chemical, medicine, or container with you to the emergency room."
        )
    if is_bite:
        lines.append(
            "- Keep the affected limb **still and immobilized**, avoid tight tourniquets or cutting the wound, and seek antivenom/emergency care immediately."
        )

    return AyurvedicSymptomResponse(
        pipeline="Emergency Triage Guard (Pre-LLM)",
        query=query,
        nlp_classification=NlpClassificationOut(
            intent="emergency.urgent_care",
            confidence=1.0,
            top_candidates=[],
            model_loaded=True,
        ),
        parallel_branches=ParallelBranchStats(
            csv_branch_count=0,
            json_branch_count=0,
            execution_ms=0,
        ),
        matched_conditions=[],
        matched_formulations=[],
        matched_symptom_clusters=[],
        matched_plants=[],
        dosha_profile=[
            DoshaWeight(dosha="Vata", weight=0),
            DoshaWeight(dosha="Pitta", weight=0),
            DoshaWeight(dosha="Kapha", weight=0),
        ],
        red_flags=red_flags,
        markdown_summary="\n".join(lines),
    )
