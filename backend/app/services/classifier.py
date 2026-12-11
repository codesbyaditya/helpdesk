from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import httpx

from app.config import get_settings
from app.services.ml_model import get_trained_ml_model

VALID_LANGUAGES = ("en", "hi", "bn", "hinglish", "banglish")
VALID_SCRIPTS = ("latin", "devanagari", "bengali", "mixed")
VALID_CATEGORIES = ("billing", "technical", "security_incident", "account", "other")
VALID_URGENCIES = ("low", "medium", "high", "critical")

# Common technical acronyms/proper nouns that appear inside Devanagari/Bengali text
# without constituting mixed-script prose.
TECH_ACRONYMS = {
    "api", "pdf", "csv", "gst", "gstin", "sac", "hsn", "pan", "upi", "neft", "utr",
    "otp", "2fa", "sso", "saml", "tls", "pgp", "vpn", "ip", "ips", "ui", "js", "ram",
    "http", "https", "json", "xml", "xss", "crm", "nda", "soc2", "sla", "qa", "rfp",
    "dpa", "cname", "dns", "ssl", "eod", "pr", "p0", "ist", "utc", "kb", "mb", "gb",
    "cehpoint", "okta", "zendesk", "chrome", "firefox", "windows", "linux", "macos",
    "android", "jio", "airtel", "hdfc", "icici", "razorpay", "phonepe", "visa",
    "oauth", "websocket", "inr", "us", "sync", "bot", "v1", "v2", "starter", "growth",
    "pro", "enterprise", "account", "not", "provisioned", "created", "at", "x",
    "ratelimit", "remaining", "inv", "id", "ids",
}

HINGLISH_LEXICON: Dict[str, float] = {
    "hai": 3.0, "hain": 3.0, "nahi": 3.0, "nahin": 3.0, "nhi": 3.0,
    "mera": 3.0, "meri": 3.0, "mere": 3.0, "hamara": 3.0, "hamare": 3.0, "hamari": 3.0,
    "hum": 2.5, "aap": 2.5, "aapka": 3.0, "aapke": 3.0, "aapko": 3.0,
    "kya": 2.8, "kyu": 3.0, "kyun": 3.0, "kyunki": 3.0, "kaise": 3.0, "kahan": 3.0,
    "kitna": 3.0, "kitne": 3.0, "jaldi": 3.0, "turant": 3.0, "abhi": 2.8,
    "pehle": 3.0, "baad": 2.8, "mein": 2.6, "se": 1.8, "ko": 1.8, "ka": 1.8,
    "ki": 1.6, "ke": 1.8, "par": 1.8, "bhi": 2.8, "toh": 2.8, "sirf": 2.5,
    "sab": 2.0, "sabhi": 3.0, "koi": 2.8, "kuch": 2.5, "kisi": 2.8,
    "dekho": 3.0, "batao": 3.0, "batayiye": 3.0, "bhejo": 3.0, "bhejiye": 3.0,
    "paise": 3.0, "paisa": 3.0, "rupay": 3.0, "gaya": 3.0, "gayi": 3.0, "gaye": 3.0,
    "gayin": 3.0, "raha": 3.0, "rahi": 3.0, "rahe": 3.0, "hua": 2.8, "hui": 2.8, "hue": 2.8,
    "hoga": 3.0, "hogi": 3.0, "karo": 3.0, "karna": 3.0, "karne": 3.0, "karke": 3.0,
    "karta": 3.0, "karti": 3.0, "karwao": 3.0, "chahiye": 3.0, "chuka": 3.0, "chuki": 3.0,
    "chuke": 3.0, "hojayega": 3.0, "jayega": 3.0, "jao": 2.8, "aaya": 3.0, "aayi": 3.0,
    "aaye": 3.0, "aa": 2.5, "dikha": 3.0, "dikh": 3.0, "dikhe": 3.0, "dikhane": 3.0,
    "dikhata": 3.0, "pad": 2.0, "padh": 3.0, "pada": 3.0, "padi": 3.0, "pade": 3.0,
    "khul": 3.0, "khula": 3.0, "khuli": 3.0, "khulne": 3.0, "khol": 3.0,
    "atka": 3.0, "atki": 3.0, "ruk": 3.0, "ruka": 3.0, "ruki": 3.0, "ruke": 3.0,
    "galti": 3.0, "subah": 3.0, "shaam": 3.0, "raat": 3.0, "mahine": 3.0, "mahina": 3.0,
    "ghante": 3.0, "lagatar": 3.0, "fir": 2.8, "phir": 3.0, "lekin": 3.0, "taaki": 3.0,
    "wale": 3.0, "wali": 3.0, "wala": 2.2, "bina": 2.8, "baar": 3.0, "saare": 3.0,
    "aakhri": 3.0, "chota": 3.0, "bada": 3.0, "badi": 3.0, "naye": 3.0, "naya": 3.0,
    "nayi": 3.0, "purana": 3.0, "purani": 3.0, "galat": 3.0, "beech": 2.8, "bahar": 3.0,
    "andar": 2.8, "upar": 2.5, "saath": 3.0, "liye": 2.8, "dena": 3.0, "lena": 3.0,
    "mil": 2.6, "mila": 3.0, "mile": 3.0, "milegi": 3.0, "milega": 3.0, "puch": 3.0,
    "pucha": 3.0, "chalta": 3.0, "chalte": 3.0, "sakte": 3.0, "sakta": 3.0, "sakti": 3.0,
    "thap": 3.0, "kaam": 3.0, "zyada": 3.0, "theek": 2.5, "mast": 3.0, "ajeeb": 3.0,
    "doosre": 3.0, "dusre": 3.0, "karein": 3.0, "lagayein": 3.0, "samajhna": 3.0,
    "pahunche": 3.0, "pahunch": 3.0, "bol": 2.8, "bola": 3.0, "bolta": 3.0, "diya": 3.0,
    "liya": 3.0, "kardiya": 3.0, "kat": 2.8, "kata": 3.0, "kate": 2.8, "bhai": 1.5,
    "kar": 2.0, "ho": 2.0, "tha": 2.8, "thi": 2.8, "the": 0.4, "pe": 1.6, "me": 1.2,
    "apne": 3.0, "apni": 3.0, "apna": 3.0, "bhej": 3.0, "sahi": 3.0, "de": 1.5,
    "do": 1.4, "hoon": 3.0, "hu": 2.5, "rahega": 3.0, "rahengi": 3.0, "pata": 2.5,
    "karwaye": 3.0, "karwata": 3.0, "karwayi": 3.0, "chalu": 1.5, "band": 1.8,
    "kal": 1.2, "aaj": 2.8, "din": 1.6, "ghar": 2.5, "ek": 1.2, "sabse": 3.0,
    "kuch": 2.6, "unka": 3.0, "unki": 3.0, "unke": 3.0, "jiske": 3.0, "jisse": 3.0,
    "usmein": 3.0, "ismein": 3.0, "iss": 2.8, "us": 0.5, "kabhi": 3.0, "jabki": 3.0,
    "ja": 2.5, "gira": 3.0, "rakh": 3.0, "rakhte": 3.0, "rakha": 3.0, "rakhe": 3.0,
    "karwa": 3.0, "lagao": 3.0, "halke": 3.0, "halkasa": 3.0, "hilta": 3.0, "kha": 3.0,
    "jao": 3.0, "bhejna": 3.0, "lag": 2.8, "laga": 2.8, "lage": 2.8, "lagi": 2.8,
    "karni": 3.0, "karwa": 3.0, "baaki": 3.0, "maza": 3.0, "sikhate": 3.0, "jaise": 3.0,
    "utha": 3.0, "karwao": 3.0, "karunga": 3.0, "karega": 3.0, "karegi": 3.0,
}

BANGLISH_LEXICON: Dict[str, float] = {
    "amar": 3.2, "amader": 3.2, "ami": 3.0, "apni": 3.0, "apnar": 3.2, "apnader": 3.2,
    "tumi": 3.0, "tomar": 3.0, "dada": 3.2, "noy": 3.2, "ache": 3.2, "achen": 3.2,
    "chilo": 3.2, "chhilo": 3.2, "hobe": 3.2, "hocche": 3.5, "hoche": 3.5,
    "hoyeche": 3.5, "hoyni": 3.5, "holo": 3.2, "hoy": 3.0, "hobar": 3.2,
    "korbo": 3.5, "korben": 3.5, "korchi": 3.5, "korche": 3.5, "korchen": 3.5,
    "kore": 3.0, "korechi": 3.5, "koreche": 3.5, "korechen": 3.5, "kori": 3.2,
    "korle": 3.2, "kora": 3.0, "korte": 3.5, "korun": 3.5, "koriye": 3.5, "korlam": 3.5,
    "kintu": 3.2, "aar": 3.0, "ebong": 3.2, "tobe": 3.2, "tao": 3.0, "tarpor": 3.2,
    "jodio": 3.2, "karon": 3.0, "keno": 3.2, "kivabe": 3.5, "kibhabe": 3.5,
    "kothay": 3.5, "kobe": 3.2, "koto": 3.2, "kotodin": 3.5, "keu": 3.2, "karor": 3.5,
    "kono": 3.2, "kichu": 3.2, "sob": 3.0, "sobai": 3.2, "sobar": 3.2, "sobsomoy": 3.5,
    "sudhu": 3.2, "ekdom": 3.2, "ekhoni": 3.5, "ekhon": 3.2, "taratari": 3.5,
    "khub": 3.2, "besi": 3.0, "beshi": 3.2, "ektu": 3.5, "ektai": 3.5, "aro": 3.0,
    "ekta": 3.2, "duto": 3.2, "tinte": 3.2, "porpor": 3.5, "sathe": 3.2, "songe": 3.2,
    "jonne": 3.5, "jonno": 3.5, "theke": 3.5, "moddhe": 3.5, "modhye": 3.5,
    "pore": 2.8, "opor": 3.0, "baire": 3.2, "charai": 3.5, "chara": 3.0,
    "niye": 3.2, "diye": 2.4, "diyeche": 3.5, "diyechi": 3.5, "dewa": 3.2, "debo": 3.5,
    "deben": 3.5, "pathaben": 3.5, "pathalam": 3.5, "pathiye": 3.5, "pathan": 3.2,
    "esche": 3.5, "asche": 3.5, "aslo": 3.5, "asbe": 3.5, "pawa": 3.2,
    "peyechi": 3.5, "peyechen": 3.5, "pacchi": 3.5, "parchi": 3.5, "parchen": 3.5,
    "parbo": 3.5, "parben": 3.5, "jacche": 3.5, "jache": 3.5, "gelam": 3.5, "gelo": 3.2,
    "geche": 3.5, "giye": 3.5, "thake": 3.2, "thakbe": 3.5, "thakle": 3.5,
    "dekha": 3.0, "dekhache": 3.5, "dekhche": 3.5, "dekhalo": 3.5, "dekhlam": 3.5,
    "bole": 2.8, "bolche": 3.5, "bolben": 3.5, "bhalo": 3.2, "sundor": 3.2,
    "khali": 2.8, "puro": 3.2, "purono": 3.5, "notun": 3.2, "bhul": 3.2,
    "bhulboshoto": 3.5, "sothik": 3.5, "somoy": 3.2, "sokal": 3.2, "sokale": 3.5,
    "bikel": 3.2, "bikele": 3.5, "ratre": 3.5, "aj": 2.5, "ajkei": 3.5, "kalkei": 3.5,
    "diner": 3.2, "ghonta": 3.2, "ghontar": 3.5, "ghontay": 3.5, "taka": 3.2,
    "katche": 3.5, "kete": 3.2, "katlo": 3.5, "bondho": 3.2, "theme": 2.2,
    "hariye": 3.5, "jome": 3.2, "ghurche": 3.5, "kapche": 3.5, "uthe": 3.2,
    "dhuke": 3.5, "dhukte": 3.5, "beriye": 3.5, "ojona": 3.5, "ojana": 3.5,
    "bhoy": 3.2, "subidha": 3.5, "dorkar": 3.2, "lagbe": 3.5, "lagche": 3.5,
    "naki": 3.2, "kina": 3.0, "tai": 2.8, "seta": 3.2, "eta": 2.5, "ota": 3.0,
    "jate": 3.2, "jodi": 3.2, "tader": 3.2, "onar": 3.2, "unar": 3.5, "apnara": 3.2,
    "amra": 3.2, "gulo": 3.5, "gulor": 3.5, "niyechi": 3.5, "pouchacche": 3.5,
    "dewar": 3.5, "neoway": 3.5, "ektao": 3.5, "dhore": 3.2, "baje": 3.0,
    "bhore": 3.2, "muhurter": 3.5, "darun": 3.2, "laglo": 3.5, "dichhe": 3.5,
    "dilam": 3.5, "cheyechen": 3.5, "janate": 3.2, "dekhi": 3.0, "lagan": 3.0,
    "komiyechi": 3.5, "bad": 1.2, "jabe": 3.2, "chakri": 3.0, "chaiche": 3.5,
    "korechilam": 3.5, "diyechilam": 3.5, "parchi": 3.5, "parchen": 3.5, "parbo": 3.5,
    "niye": 3.2, "je": 1.8, "jeta": 3.2, "jara": 3.2, "er": 1.6, "te": 1.8,
    "ekta": 3.2, "ekdom": 3.2, "choto": 3.2, "pelam": 3.5, "majhe": 3.2, "majhpothe": 3.5,
    "bhenge": 3.5, "mon": 2.5, "mone": 3.0, "hoye": 3.2, "korlam": 3.5,
    "jachi": 3.5, "jacchi": 3.5, "bujhte": 3.5, "sekhano": 3.5, "bhalo": 3.2,
    "pathanor": 3.5, "proshno": 3.5, "niye": 3.2, "ekhane": 3.2, "kotha": 3.2,
    "bolte": 3.2, "chai": 3.2, "chilo": 3.2, "dekhun": 3.5, "korun": 3.5,
    "jache": 3.5, "ekhon": 3.2, "aro": 3.0, "bar": 1.4, "ar": 1.4,
}

# Multilingual weighted patterns: (pattern, weight)
CATEGORY_PATTERNS: Dict[str, List[Tuple[str, float]]] = {
    "security_incident": [
        # English / shared
        ("active breach", 5.0), ("ransomware", 5.0), ("extortion", 5.0), ("pii leak", 5.0),
        ("data leak", 4.5), ("hijack", 4.5), ("hijacked", 4.5), ("credential stuffing", 5.0),
        ("brute-force", 4.5), ("brute force", 4.5), ("phishing", 4.5), ("xss", 4.5),
        ("script tag", 4.0), ("unauthorized api key", 4.5), ("unknown api key", 4.5),
        ("sync-bot", 4.0), ("oauth", 3.5), ("unfamiliar login", 4.0), ("unknown device", 4.0),
        ("soc2", 4.0), ("ip allowlist", 4.0), ("allowlisting", 4.0), ("tls", 3.8),
        ("pgp", 4.0), ("data retention", 3.5), ("audit log retention", 3.8),
        ("weak password", 3.8), ("password reset flood", 4.2), ("account takeover", 4.5),
        ("impersonating", 4.0), ("fake billing email", 4.2), ("card verification", 2.5),
        ("former employee", 3.5), ("api key exposed", 4.5), ("webhook signing secret", 4.2),
        ("webhook secret", 4.2), ("hack", 4.5), ("hacked", 4.5), ("breach", 4.5),
        ("bulk export", 3.5), ("security incident", 4.5), ("security team", 2.5),
        ("spam", 3.2), ("disposable", 2.8), ("compromised", 4.2), ("revoked", 2.5),
        ("security tickets", 3.5), ("foreign ips", 3.5),
        # Hindi Devanagari
        ("हैक", 6.0), ("हाईजैक", 5.5), ("फिरौती", 5.5), ("फ़िशिंग", 5.0),
        ("ब्रूट-फोर्स", 5.0), ("क्रेडेंशियल स्टफिंग", 5.5), ("लीक", 4.5),
        ("अनजान डिवाइस", 4.8), ("अनजान api कुंजी", 4.8), ("अनजान oauth", 5.0),
        ("सुरक्षा टीम", 3.8), ("सुरक्षा रिपोर्ट", 4.0), ("ऑडिट लॉग", 3.5),
        ("सुरक्षा टिकट", 4.5), ("पब्लिक pgp", 4.5), ("tls 1.1", 4.2),
        ("रिटेंशन", 4.0), ("ऑफिस ip", 4.2), ("लॉगिन सीमित", 4.5),
        ("पासवर्ड हमले", 4.8), ("कमज़ोर पासवर्ड", 4.5), ("फर्जी बिलिंग ईमेल", 4.8),
        ("रिटेंशन नीति", 4.0), ("pgp कुंजी", 4.5), ("स्पैम", 4.0),
        ("कॉम्प्रोमाइज्ड", 4.8), ("सीक्रेट लीक", 4.8), ("xss स्क्रिप्ट", 4.8),
        ("2fa बंद कर दिया", 5.0), ("रिकवरी ईमेल बदल", 4.5),
        # Bangla Bengali
        ("হ্যাক", 6.0), ("হাইজ্যাক", 5.5), ("মুক্তিপণ", 5.5), ("ফিশিং", 5.0),
        ("ব্রুট-ফোর্স", 5.0), ("ক্রেডেনশিয়াল স্টাফিং", 5.5), ("ফাঁস", 4.5),
        ("অচেনা ডিভাইস", 4.8), ("অজানা api কী", 4.8), ("অজানা oauth", 5.0),
        ("সিকিউরিটি রিপোর্ট", 4.0), ("সিকিউরিটি টিম", 3.8), ("দুর্বল পাসওয়ার্ড", 4.5),
        ("সিকিউরিটি টিকিট", 4.5), ("pgp কী", 4.5), ("tls 1.1", 4.2),
        ("অডিট লগ", 3.8), ("ব্যাকআপে কতদিন", 4.0), ("লগইন সীমাবদ্ধ", 4.5),
        ("ভুয়া বিলিং ইমেইল", 4.8), ("অফিস আইপি", 4.2), ("স্প্যাম", 4.0),
        ("লগইন অ্যালার্ট", 4.2), ("এক্সপোর্ট হয়েছে", 3.8), ("2fa বন্ধ করে", 5.0),
        # Hinglish / Banglish
        ("account hack", 5.5), ("hack ho gaya", 5.5), ("keu login koreche", 5.2),
        ("ojana device", 4.8), ("ojona device", 4.8), ("login alert", 4.2),
        ("purane employee", 4.5), ("purono employee", 4.5), ("fake billing email", 4.8),
        ("weak password", 4.5), ("phishing ticket", 4.8), ("secret leak", 4.8),
        ("office vpn ip", 4.5), ("reset flood", 4.5), ("unknown oauth", 5.0),
        ("ojana oauth", 5.0), ("api key", 3.8), ("audit log", 3.5),
        ("2fa off", 3.5), ("backup mein kitne", 4.2), ("backup e kotodin", 4.2),
        ("tls 1.1", 4.2), ("pgp key", 4.5), ("soc2", 4.5), ("bulk data download", 4.2),
    ],
    "billing": [
        # English / shared
        ("gst", 3.8), ("gstin", 4.0), ("invoice", 3.8), ("sac", 3.5), ("hsn", 3.5),
        ("receipt", 3.5), ("refund", 4.2), ("billing", 3.5), ("billed", 3.8),
        ("debited", 4.0), ("charged", 3.8), ("duplicate billing", 4.5),
        ("duplicate seat charge", 4.5), ("unauthorized charge", 4.2),
        ("payment", 3.5), ("paid", 3.2), ("upi", 3.4), ("razorpay", 3.8), ("neft", 4.0), ("utr", 3.8),
        ("auto-pay", 4.0), ("e-mandate", 4.2), ("mandate", 3.8), ("promo code", 4.2),
        ("coupon", 4.0), ("discount", 3.5), ("prorated", 4.0), ("prorated credit", 4.2),
        ("credit", 3.2), ("bill", 3.2), ("seat credits", 4.0), ("vendor registration", 3.5), ("pan/", 3.2),
        ("sales tax", 4.0), ("international tax", 4.0), ("wire transfer", 4.0),
        ("downgraded to free", 4.2), ("non-payment", 4.5), ("payouts", 4.2),
        ("billing api", 4.5), ("checkout", 3.5), ("inr ", 2.8), ("corporate card", 3.5),
        ("card update", 3.5), ("expiring corporate card", 4.0), ("billing glitch", 4.5),
        ("annual plan", 3.2), ("subscription", 3.5), ("renewal", 3.2), ("renew", 3.0),
        ("taka", 3.2), ("paisa", 3.2), ("paise", 3.2), ("money", 2.5),
        # Hindi Devanagari
        ("इनवॉइस", 4.2), ("जीएसटी", 4.2), ("बिलिंग", 4.2), ("बिल", 3.6),
        ("रसीद", 4.0), ("रिफंड", 4.5), ("पेमेंट", 3.8), ("पैसे कट", 4.5),
        ("दो बार कट", 4.8), ("चार बार", 3.5), ("सब्सक्रिप्शन", 3.5), ("कूपन", 4.2),
        ("प्रोमो कोड", 4.5), ("ऑटो-पे", 4.2), ("मैंडेट", 4.0), ("टैक्स", 3.8),
        ("छूट", 3.5), ("क्रेडिट", 3.2), ("कार्ड", 3.0), ("भुगतान", 3.8),
        ("ऑटो-डेबिट", 4.5), ("कट गए", 4.2), ("रुपये", 3.2),
        # Bangla Bengali
        ("ইনভয়েস", 4.2), ("জিএসটি", 4.2), ("বিলিং", 4.2), ("বিল", 3.6),
        ("রসিদ", 4.0), ("রিফান্ড", 4.5), ("পেমেন্ট", 3.8), ("টাকা কেটে", 4.5),
        ("দুইবার কেটে", 4.8), ("সাবস্ক্রিপশন", 3.5), ("প্রোমো কোড", 4.5),
        ("অটো-পে", 4.2), ("ম্যান্ডেট", 4.0), ("ট্যাক্স", 3.8), ("ডিসকাউন্ট", 3.5),
        ("কার্ড", 3.0), ("শোধ", 3.5), ("কেটে নিয়েছে", 4.5), ("টাকা", 3.0),
        # Hinglish / Banglish
        ("kat gaya", 4.2), ("katche", 4.2), ("kete niyeche", 4.5),
        ("paise kat", 4.5), ("dubar", 4.0), ("mahine ka bill", 4.0),
        ("extra seats ka charge", 4.5), ("extra seat charge", 4.5),
        ("plan free", 4.0), ("plan active nahi", 4.2), ("subscription active hoyni", 4.5),
        ("auto-charge", 4.5), ("gateway error", 3.2), ("card decline", 4.0),
    ],
    "technical": [
        # English / shared
        ("500", 3.5), ("502", 4.0), ("503", 4.0), ("504", 4.0), ("429", 4.0),
        ("api endpoint", 4.0), ("endpoint", 3.2), ("webhook", 3.8), ("webhooks", 3.8),
        ("csv export", 4.0), ("export", 2.4), ("pagination", 4.0), ("rate limit", 4.0),
        ("rate-limit", 4.0), ("x-ratelimit", 4.5), ("scrollbar", 4.0), ("ui overlap", 4.2),
        ("ui issue", 3.8), ("pdf preview", 3.8), ("attachment preview", 4.0),
        ("analytics page", 3.8), ("slow query", 4.0), ("15 seconds", 3.5),
        ("websocket", 4.2), ("crm sync", 4.2), ("connector", 3.5), ("inbound email", 3.8),
        ("saml callback", 4.5), ("500 error", 4.5), ("white screen", 4.5),
        ("blank white screen", 4.8), ("js typeerror", 4.8), ("js error", 4.5),
        ("memory leak", 4.8), ("4 gb ram", 4.5), ("crashes chrome", 4.5),
        ("chrome crash", 4.5), ("data corruption", 4.5), ("webhook loop", 4.8),
        ("storage error", 4.0), ("screenshot", 3.0), ("hyphenated", 3.8),
        ("partial search", 3.8), ("keyboard shortcut", 3.5), ("shortcuts", 3.2),
        ("created_at", 3.5), ("iso-8601", 3.8), ("stalls", 3.8), ("outage", 3.8),
        ("technical", 3.5), ("fault", 3.5), ("bug", 3.5), ("crash", 3.5), ("crashed", 3.5),
        ("not working", 3.2), ("broken", 3.2), ("timeout", 3.2), ("glitch", 3.0),
        ("server error", 3.8), ("api", 2.8), ("error", 2.6), ("issue", 1.8),
        # Hindi Devanagari
        ("एंडपॉइंट", 4.2), ("वेबहुक", 4.2), ("पेजिनेशन", 4.2), ("स्क्रॉलबार", 4.2),
        ("रेट-लिमिट", 4.5), ("सफेद स्क्रीन", 4.8), ("क्रैश", 4.2), ("सिंक", 3.8),
        ("अपलोड", 3.5), ("प्रीव्यू", 3.8), ("एनालिटिक्स", 3.8), ("स्टोरेज एरर", 4.5),
        ("एरर आ रहा", 3.8), ("धीमा", 3.2), ("15 सेकंड", 3.8), ("रैम", 4.0),
        ("शॉर्टकट", 3.5), ("कॉलम", 3.2), ("हाइफन", 4.0), ("ui गड़बड़ी", 4.5),
        ("डाउनलोड रुक", 4.5), ("40% पर आकर", 4.5), ("एक्सपोर्ट करने पर", 4.2),
        ("टिकट बनना बंद", 4.5), ("इनबाउंड ईमेल", 4.5), ("500 एरर", 4.5),
        ("स्क्रीनशॉट", 3.8), ("websocket", 4.5), ("crm", 3.5),
        # Bangla Bengali
        ("এন্ডপয়েন্ট", 4.2), ("ওয়েবহুক", 4.2), ("পেজিনেশন", 4.2), ("স্ক্রলবার", 4.2),
        ("রেট-লিমিট", 4.5), ("সাদা স্ক্রিন", 4.8), ("ক্র্যাশ", 4.2), ("সিঙ্ক", 3.8),
        ("আপলোড", 3.5), ("প্রিভিউ", 3.8), ("অ্যানালিটিক্স", 3.8), ("স্টোरेज এরর", 4.5),
        ("স্টোরেজ এরর", 4.5), ("এরর দিচ্ছে", 3.8), ("১৫ সেকেন্ড", 3.8), ("র‍্যাম", 4.0),
        ("শর্টকাট", 3.5), ("কলাম", 3.2), ("হাইফেন", 4.0), ("আউটেজ", 4.0),
        ("৪৫% এ গিয়ে", 4.5), ("ডাউনলোড করতে গেলে", 3.8), ("ইনবাউন্ড ইমেইল", 4.5),
        ("৫০০ এরর", 4.5), ("স্ক্রিনশট", 3.8), ("অন্য গ্রাহকের মেসেজ", 4.8),
        ("ফিল্টার ড্রপডাউন", 4.2), ("সার্চে আসছে না", 4.2),
        # Hinglish / Banglish
        ("ui overlap", 4.2), ("csv export", 4.2), ("white screen", 4.8),
        ("chrome crash", 4.5), ("webhook loop", 4.8), ("crm sync", 4.2),
        ("500 error", 4.5), ("storage error", 4.2), ("rate-limit", 4.2),
        ("partial search", 4.0), ("inline preview", 4.0), ("server logs", 3.5),
        ("created_at", 3.8), ("scrollbar", 4.2), ("pagination", 4.2),
        ("inbound email", 4.2), ("websocket", 4.2), ("40% ", 3.8), ("45% ", 3.8),
        ("analytics page", 4.0), ("screenshot", 3.5), ("columns", 3.5), ("column", 3.5),
    ],
    "account": [
        # English / shared
        ("2fa", 3.8), ("otp", 3.8), ("otps", 3.8), ("authenticator", 4.2),
        ("backup codes", 4.2), ("invite link", 4.2), ("role permission", 4.2),
        ("supervisor role", 4.2), ("ownership transfer", 4.5), ("workspace display name", 4.2),
        ("display name", 3.8), ("bilingual", 3.5), ("signature", 3.8),
        ("merge two customer", 4.2), ("merge", 3.2), ("timezone", 4.2), ("asia/kolkata", 4.2),
        ("notification sound", 4.0), ("desktop chime", 4.0), ("archive inactive", 4.2),
        ("archive queue", 4.0), ("deactivated user", 3.8), ("assignee dropdown", 4.0),
        ("avatar upload", 4.2), ("profile photo", 4.0), ("primary email", 3.8),
        ("logged out every 5", 4.2), ("session cookies", 4.0), ("admin permissions", 4.2),
        ("sso lockout", 4.5), ("toggling sso", 4.5), ("sso enforcement", 4.5),
        ("account not provisioned", 4.5), ("owner account deleted", 4.5),
        ("empty workspace", 4.2), ("false fraud flag", 4.5), ("locked out", 4.2),
        ("lockout", 4.2), ("403 error", 3.5), ("jio/airtel", 3.8), ("sms verification", 3.8),
        ("deactivated", 3.0), ("verification", 2.5), ("login", 2.8), ("sign in", 2.8),
        ("password", 2.5), ("cannot log in", 3.5), ("can't login", 3.5),
        # Hindi Devanagari
        ("2fa", 3.8), ("ओटीपी", 4.2), ("इनवाइट लिंक", 4.5), ("सुपरवाइज़र", 4.2),
        ("ओनरशिप", 4.5), ("ओनर", 3.8), ("वर्कस्पेस का नाम", 4.2), ("सिग्नेचर", 4.0),
        ("समय क्षेत्र", 4.2), ("आवाज़ बंद", 4.0), ("आर्काइव", 3.8), ("ड्रॉपडाउन", 3.0),
        ("प्रोफाइल फोटो", 4.2), ("मुख्य ईमेल", 4.0), ("लॉगआउट", 4.2), ("लॉकआउट", 4.5),
        ("परमिशन", 3.8), ("रोल", 3.5), ("प्रोफाइल", 3.2), ("बैकअप कोड", 4.2),
        ("खाली नया वर्कस्पेस", 4.5), ("डिसेबल", 3.8), ("बाहर लॉक", 4.5),
        # Bangla Bengali
        ("ওটিপি", 4.2), ("ইনভাইট লিঙ্ক", 4.5), ("সুপারভাইজার", 4.2), ("ওনারশিপ", 4.5),
        ("ওয়ার্কস্পেসের নাম", 4.2), ("সিগনেচার", 4.0), ("টাইমজোন", 4.2),
        ("সাউন্ড বন্ধ", 4.0), ("আর্কাইভ", 3.8), ("প্রোফাইল ছবি", 4.2),
        ("মূল ইমেইল", 4.0), ("লগআউট", 4.2), ("লকআউট", 4.5), ("পারমিশন", 3.8),
        ("রোল", 3.5), ("প্রোফাইল", 3.2), ("অথেনটিকেটর", 4.2), ("ডিসএবল", 3.8),
        ("ফাঁকা নতুন ওয়ার্কস্পেস", 4.5), ("হোস্ট", 2.0),
        # Hinglish / Banglish
        ("2fa", 3.8), ("otp", 3.8), ("backup code", 4.2), ("invite link", 4.2),
        ("ownership transfer", 4.5), ("display name", 4.0), ("signature", 3.8),
        ("timezone", 4.2), ("sound mute", 4.0), ("sound bondho", 4.0),
        ("archive", 3.8), ("profile photo", 4.2), ("logout", 4.2), ("lockout", 4.5),
        ("permission", 3.8), ("role edit", 4.0), ("empty workspace", 4.2),
        ("fraud flag", 4.2), ("merge", 3.5), ("intern", 3.5),
    ],
    "other": [
        # English / shared
        ("feature suggestion", 4.5), ("keyboard triage", 4.5), ("partnership", 4.2),
        ("reseller", 4.5), ("sidebar design", 4.0), ("roadmap webinar", 4.5),
        ("case studies", 4.2), ("case study", 4.2), ("reporting templates", 4.2),
        ("excel template", 4.0), ("zendesk", 4.5), ("migrate", 4.2), ("migration", 4.2),
        ("historical tickets", 4.0), ("sandbox", 4.2), ("training session", 4.2),
        ("onboarding walkthrough", 4.2), ("cname", 4.5), ("dpa", 4.5),
        ("data processing addendum", 4.5), ("rfp", 4.5), ("on-prem", 4.0),
        ("data residency", 4.5), ("ssl certificate", 4.5), ("portal ssl", 4.8),
        ("connection is not private", 4.5), ("privacy error", 4.5),
        ("account manager", 4.0), ("legal hold", 4.5), ("regulatory", 4.5),
        ("takedown notice", 4.5), ("go-live", 4.5), ("provisioning", 4.0),
        ("executive escalation", 4.2), ("sla breach", 4.0), ("wrong tenant data", 4.5),
        ("test tickets", 3.8), ("press/pr", 4.5), ("social media", 4.0),
        ("fintech", 3.5), ("webinar", 4.0), ("positive feedback", 3.5),
        # Hindi Devanagari
        ("सुझाव", 4.0), ("पार्टनरशिप", 4.5), ("रीसेलर", 4.5), ("सराहना", 4.2),
        ("रोडमैप वेबिनार", 4.5), ("केस स्टडी", 4.5), ("एक्सेल टेम्पलेट", 4.2),
        ("इम्पोर्ट", 3.8), ("सैंडबॉक्स", 4.5), ("ट्रेनिंग सेशन", 4.5), ("ऑनबोर्डिंग", 3.8),
        ("कस्टम डोमेन", 4.2), ("dpa", 4.5), ("डेटा रेजिडेंसी", 4.5), ("ssl सर्टिफिकेट", 4.5),
        ("अकाउंट मैनेजर", 4.2), ("कानूनी जांच", 4.5), ("नियामक नोटिस", 4.8),
        ("गो-लाइव", 4.5), ("टेस्ट टिकट", 4.2), ("सोशल मीडिया", 4.2), ("प्राइवेसी एरर", 4.5),
        ("इंसिडेंट कॉल", 4.0), ("sla उल्लंघन", 4.2),
        # Bangla Bengali
        ("পরামর্শ", 4.0), ("পার্টনারশিপ", 4.5), ("রিসেলার", 4.5), ("ওয়েবিনার", 4.5),
        ("কেস স্টাডি", 4.5), ("টেমপ্লেট", 4.2), ("মাইগ্রেশন", 4.5), ("ইমপোর্ট", 3.8),
        ("স্যান্ডবক্স", 4.5), ("ট্রেনিং সেশন", 4.5), ("অনবোর্ডিং", 3.8),
        ("কাস্টম ডোমেইন", 4.2), ("ডেটা রেসিডেন্সি", 4.5), ("অ্যাকাউন্ট ম্যানেজার", 4.2),
        ("লিগ্যাল হোল্ড", 4.5), ("রেগুলেটরি", 4.8), ("গো-লাইভ", 4.5),
        ("প্রাইভেসি এরর", 4.5), ("সোশ্যাল মিডিয়া", 4.2), ("টেস্ট ডেটা", 4.2),
        ("টেস্ট টিকিট", 4.2), ("এস্ক্যালেশন", 4.0), ("রোলব্যাক", 3.8),
        # Hinglish / Banglish
        ("triage mode", 4.5), ("reseller", 4.5), ("webinar", 4.2), ("case study", 4.2),
        ("excel template", 4.2), ("zendesk", 4.5), ("sandbox", 4.5), ("cname", 4.5),
        ("dpa", 4.5), ("rfp", 4.5), ("data residency", 4.5), ("ssl", 3.8),
        ("account manager", 4.2), ("legal hold", 4.5), ("regulatory", 4.8),
        ("go-live", 4.5), ("sla breach", 4.2), ("social media", 4.2),
        ("onboarding", 3.8), ("training session", 4.2), ("routing rule", 4.2),
        ("routing rules", 4.2), ("bulk json import", 4.2), ("test data", 4.0),
    ],
}

URGENCY_PATTERNS: Dict[str, List[Tuple[str, float]]] = {
    "critical": [
        # English / shared
        ("active breach", 5.0), ("ransomware", 5.0), ("extortion", 5.0), ("pii leak", 5.0),
        ("hijacked", 4.8), ("hijack", 4.5), ("credential stuffing", 4.8),
        ("complete outage", 5.0), ("100% of production", 5.0), ("completely down", 4.8),
        ("entire organization locked out", 5.0), ("entire", 2.0), ("workspace suspended", 4.8),
        ("locked 10 minutes ago", 4.8), ("45 support agents", 4.5), ("50,000 users", 4.5),
        ("in 30 mins", 4.8), ("30 minutes", 4.2), ("in 2 hours", 4.2), ("p0", 4.8),
        ("fatal error", 4.5), ("four times", 4.5), ("50 times per second", 4.8),
        ("white-screen crash", 4.5), ("white screen", 4.2), ("blank white screen", 4.5),
        ("4 gb ram", 4.5), ("crashes chrome", 4.2), ("data corruption", 4.8),
        ("blocking all logins", 4.8), ("blocking all customer", 4.8),
        ("cannot submit urgent tickets", 4.5), ("takedown notice", 4.8), ("within 1 hour", 4.5),
        ("emergency", 4.2), ("lock workspace now", 5.0), ("immediately", 2.5),
        ("malicious oauth", 4.8), ("mass account lock", 4.8), ("empty workspace", 4.5),
        ("disabled", 3.2), ("wrong tenant data", 4.8), ("executive escalation", 4.5),
        ("press/pr inquiry", 4.5), ("live settlement", 4.2), ("unauthorized charge", 4.2),
        ("unrecognized charge", 4.2), ("whole organization got suspended", 5.0),
        ("without auth", 4.5), ("taking our api down", 4.8),
        # Hindi Devanagari
        ("तुरंत मदद: मेरा अकाउंट हैक", 5.0), ("तुरंत लॉक करें", 5.0), ("तुरंत बंद करें", 4.8),
        ("पूरी सेवा ठप", 5.0), ("पूरी API सेवा ठप", 5.0), ("पूरी तरह बंद", 4.8),
        ("पूरी कंपनी", 4.5), ("पूरा वर्कस्पेस बंद", 4.8), ("फिरौती", 5.0),
        ("सफेद स्क्रीन", 4.5), ("दूसरे अकाउंट का डेटा", 4.8), ("कोई लॉगिन नहीं कर पा रहा", 4.8),
        ("4 GB रैम", 4.5), ("सेकंड में 50 बार", 4.8), ("एक घंटे में चार बार", 4.8),
        ("2 घंटे में खत्म", 4.5), ("1 घंटे के भीतर", 4.5), ("30 मिनट में गो-लाइव", 4.8),
        ("रोलैक करें", 4.5), ("रोलबैक करें", 4.5), ("सोशल मीडिया", 4.2),
        ("हाईजैक", 4.8), ("12 टीम अकाउंट ब्लॉक", 4.8), ("45 एजेंट लॉगिन नहीं", 4.8),
        ("खाली नया वर्कस्पेस", 4.5), ("ओनर अकाउंट डिसेबल", 4.5),
        # Bangla Bengali
        ("সম্পূর্ণ আউটেজ", 5.0), ("পুরোপুরি বন্ধ", 4.8), ("পুরো ওয়ার্কস্পেস লক", 5.0),
        ("মুক্তিপণ", 5.0), ("হাইজ্যাক", 4.8), ("সাদা স্ক্রিন", 4.5),
        ("অন্য কোম্পানির ডেটা", 4.8), ("কেউ ঢুকতে পারছে না", 4.8), ("৪ জিবি র‍্যাম", 4.5),
        ("সেকেন্ডে ৫০ বার", 4.8), ("এক ঘণ্টায় চারবার", 4.8), ("২ ঘণ্টায় মেয়াদ শেষ", 4.5),
        ("১ ঘণ্টার মধ্যে", 4.5), ("৩০ মিনিটে গো-লাইভ", 4.8), ("রোলব্যাক", 4.5),
        ("সোশ্যাল মিডিয়া", 4.2), ("১২টি অ্যাকাউন্ট", 4.8), ("৪৫ জন এজেন্ট", 4.8),
        ("ফাঁকা নতুন ওয়ার্কস্পেস", 4.5), ("ওনার অ্যাকাউন্ট হঠাৎ ডিসএবল", 4.5),
        ("কোনো গ্রাহক টিকিট দিতে পারছেন না", 4.8), ("অচেনা ডিভাইস", 3.5), ("এখনই", 3.2),
        # Hinglish / Banglish
        ("hack ho gaya hai", 5.0), ("jaldi dekho", 4.2), ("turant lock karo", 5.0),
        ("keu login koreche", 4.8), ("puro system down", 5.0), ("poora system down", 5.0),
        ("puro outage", 5.0), ("puro bondho", 4.8), ("sab agents ruk gaye", 4.8),
        ("sob agent atke geche", 4.8), ("4 baar", 4.5), ("4bar", 4.5),
        ("50 baar", 4.8), ("50bar", 4.8), ("4 gb ram", 4.5), ("white screen", 4.5),
        ("kisi aur company ka data", 4.8), ("onno client er data", 4.8),
        ("bina login ke", 4.5), ("login charai", 4.5), ("extortion", 5.0),
        ("hijack", 4.8), ("lockout", 4.5), ("30 min", 4.5), ("1 ghante", 4.2), ("1 ghontar", 4.2),
        ("2 ghante", 4.0), ("2 ghontay", 4.0), ("social media", 4.2), ("rollback", 4.5),
        ("45 agents", 4.5), ("45jon", 4.5), ("12 accounts", 4.5), ("12ta", 4.5),
        ("empty workspace", 4.5), ("khali notun workspace", 4.5),
        ("abhi revoke", 4.8), ("sob token revoke", 4.8), ("freeze karo", 4.8),
        ("freeze korun", 4.8), ("abhi rollback", 4.8), ("ekhoni rollback", 4.8),
        ("disabled", 4.0), ("band ho gayin", 4.2), ("bondho", 2.0), ("thap hai", 4.5),
        ("puro down", 4.8), ("band pada hai", 4.8), ("ekhoni", 3.5), ("turant", 3.2),
    ],
    "high": [
        # English / shared
        ("twice", 4.2), ("double", 4.0), ("refund the extra", 4.2), ("downgraded", 4.0),
        ("payment failed but", 4.2), ("deducted", 3.5), ("suspension warning", 4.2),
        ("before 4 pm", 4.2), ("returning http 50", 3.8), ("40% of our requests", 4.2),
        ("stopped syncing", 4.2), ("500 error", 3.8), ("rejecting valid", 4.0),
        ("disconnected", 3.8), ("stuck at 0%", 4.2), ("brute-force", 4.2),
        ("120 failed login", 4.2), ("unknown api key", 4.2), ("xss", 4.0),
        ("4,000 customer emails", 4.2), ("possibly leaked", 4.2), ("account takeover", 4.2),
        ("lost my authenticator", 4.2), ("suspended mistakenly", 4.2),
        ("logged out every 5", 4.2), ("ownership transfer", 4.0), ("zero 2fa otps", 4.2),
        ("lost admin permissions", 4.2), ("48 hours", 4.0), ("tomorrow morning", 4.0),
        ("by 10 am tomorrow", 4.2), ("ssl certificate expired", 4.2),
        ("unreachable before renewal", 4.2), ("by end of day", 4.0),
        ("not enabled", 4.0), ("not activated", 4.0), ("not active", 3.8),
        ("as soon as possible", 3.6), ("urgent", 3.0),
        # Hindi Devanagari
        ("दो बार कट", 4.5), ("रिफंड करें", 3.8), ("सस्पेंशन अलर्ट", 4.2),
        ("पेमेंट फेल्ड", 3.8), ("बार-बार 50", 4.0), ("बंद हो गया है", 4.0),
        ("अपलोड नहीं हो रहे", 4.0), ("0% पर अटका", 4.2), ("पासवर्ड हमले", 4.2),
        ("रात 3 बजे", 4.0), ("4,000 ईमेल", 4.2), ("संदेह है", 3.8),
        ("2FA लॉक हो गया", 4.2), ("हर 5 मिनट में", 4.2), ("403 एरर", 3.8),
        ("otp नहीं आ रहा", 4.2), ("हट गई", 3.8), ("48 घंटे", 4.0),
        ("कल सुबह", 4.0), ("कल 10 बजे", 4.2), ("ssl सर्टिफिकेट खत्म", 4.2),
        ("आज शाम तक", 4.0), ("तुरंत", 2.5), ("आज ही", 3.5),
        ("दोबारा", 1.5), ("फ्री प्लान पर", 4.2), ("चेतावनी", 3.2),
        # Bangla Bengali
        ("দুইবার কেটেছে", 4.5), ("আজই", 3.5), ("সাসপেনশন নোটিশ", 4.2),
        ("চালু হয়নি", 3.8), ("৪০% রিকোয়েস্ট", 4.2), ("তৈরি হচ্ছে না", 4.0),
        ("৫০০ এরর", 4.0), ("আপলোড হচ্ছে না", 4.0), ("০% এ আটকে", 4.2),
        ("ব্রুট-ফোর্স", 4.2), ("রাত ৩টায়", 4.0), ("৪,০০০ ইমেইল", 4.2),
        ("আশঙ্কা", 3.8), ("হয়ে গেছে", 2.5), ("প্রতি ৫ মিনিটে", 4.2),
        ("৪০৩ এরর", 3.8), ("otp আসছে না", 4.2), ("চলে গেছে", 3.8),
        ("৪৮ ঘণ্টায়", 4.0), ("কাল সকালে", 4.0), ("কাল সকাল ১০টার", 4.2),
        ("ssl মেয়াদ শেষ", 4.2), ("জরুরি", 3.0), ("ফ্রি প্ল্যানে", 4.2),
        # Hinglish / Banglish
        ("do baar", 4.5), ("dubar", 4.5), ("katche kintu", 4.2), ("active hoyni", 4.2),
        ("active nahi hua", 4.2), ("40%", 4.0), ("band ho gaye", 4.0), ("bondho hoye ache", 4.0),
        ("0%", 4.0), ("brute-force", 4.2), ("rat 3tey", 4.0), ("raat 3", 4.0),
        ("4,000", 4.2), ("har 5 minute", 4.2), ("prottek 5 minute", 4.2),
        ("otp nahi aa raha", 4.2), ("otp asche na", 4.2), ("48 ghante", 4.0), ("48h", 4.0),
        ("kal subah", 4.0), ("kal sokale", 4.0), ("kal 10 am", 4.2), ("expire ho gaya", 4.0),
        ("expire hoye geche", 4.0), ("aaj shaam", 4.0), ("ajkei", 3.8), ("aaj hi", 3.8),
        ("downgrade", 4.0), ("free hoye geche", 4.2), ("suspension", 4.0),
        ("client demo", 4.0), ("disconnect", 4.0), ("upload nahi", 4.0), ("upload kora jacche na", 4.0),
        ("xss", 4.0), ("secret leak", 4.0), ("403", 3.5), ("500 error", 3.8),
        ("backup code", 4.0), ("reset flood", 4.0), ("phone utha rahe", 4.0), ("pacchi na", 4.0),
    ],
    "medium": [
        # English / shared
        ("wrong company address", 4.0), ("blank page", 4.0), ("did not apply", 4.0),
        ("keeps spinning", 4.0), ("duplicate seat", 3.8), ("mandate pending", 4.0),
        ("stalls on large", 4.0), ("45%", 3.8), ("20 minutes late", 4.0),
        ("partial searches", 4.0), ("rate limit headers missing", 4.0), ("broken preview", 4.0),
        ("12-15 seconds", 4.0), ("15 seconds", 3.8), ("bypassing filter", 4.0),
        ("still active", 3.8), ("unfamiliar login", 4.0), ("weak password", 4.0),
        ("staging log", 4.0), ("phishing email impersonating", 3.8), ("expired before", 4.0),
        ("10 minutes late", 4.0), ("permission mismatch", 4.0), ("confirmation link", 3.8),
        ("still appear in the assignee", 4.0), ("invalid file format", 4.0),
        ("migration guidance", 4.0), ("training our team", 3.8), ("sandbox", 4.0),
        ("45-minute onboarding", 4.0), ("cname verification stuck", 4.0), ("dpa signature", 4.0),
        ("pending", 3.0), ("delayed", 3.2),
        # Hindi Devanagari
        ("गलत है", 3.8), ("खाली पेज", 4.0), ("प्रोमो कोड", 3.8), ("काम नहीं कर रहा", 3.8),
        ("पेंडिंग दिखा रहा", 4.0), ("40% पर आकर", 4.0), ("20 मिनट देरी", 4.0),
        ("गायब हो गए", 4.0), ("प्रीव्यू नहीं दिखता", 4.0), ("15 सेकंड", 4.0),
        ("फ़िल्टर पार", 4.0), ("अभी भी सक्रिय", 4.0), ("कमज़ोर पासवर्ड", 4.0),
        ("स्टेजिंग लॉग", 4.0), ("फर्जी बिलिंग ईमेल", 3.8), ("समय से पहले एक्सपायर", 4.0),
        ("10 मिनट देरी", 4.0), ("अनुमति काम नहीं", 4.0), ("लिस्ट में दिख रहा", 4.0),
        ("इनवैलिड फॉर्मेट", 4.0), ("15,000 टिकट", 4.0), ("सैंडबॉक्स", 4.0),
        ("ट्रेनिंग सेशन", 4.0), ("cname वेरिफिकेशन", 4.0), ("dpa पर हस्ताक्षर", 4.0),
        # Bangla Bengali
        ("ঠিকানা ভুল", 4.0), ("ফাঁকা পেজ", 4.0), ("প্রোমো কোড", 3.8), ("শুধু ঘুরছে", 4.0),
        ("পেন্ডিং দেখাচ্ছে", 4.0), ("৪৫% এ গিয়ে", 4.0), ("২০ মিনিট দেরিতে", 4.0),
        ("হেডার নেই", 4.0), ("প্রিভিউ হচ্ছে না", 4.0), ("১৫ সেকেন্ড", 4.0),
        ("ফিল্টার এড়িয়ে", 4.0), ("এখনও সচল", 4.0), ("দুর্বল পাসওয়ার্ড", 4.0),
        ("স্টেজিং লগে", 4.0), ("ভুয়া বিলিং ইমেইল", 3.8), ("আগেই মেয়াদোত্তীর্ণ", 4.0),
        ("১০ মিনিট দেরি", 4.0), ("পারমিশন কাজ করছে না", 4.0), ("ড্রপডাউনে দেখাচ্ছে", 4.0),
        ("ইনভ্যালিড ফরম্যাট", 4.0), ("১৫,০০০ টিকিট", 4.0), ("স্যান্ডবক্স", 4.0),
        ("ট্রেনিং সেশন", 4.0), ("cname ভেরিফিকেশন", 4.0), ("dpa স্বাক্ষর", 4.0),
        # Hinglish / Banglish
        ("purana office address", 4.0), ("purono office address", 4.0), ("blank page", 4.0),
        ("ghoom raha", 4.0), ("ghurche", 4.0), ("pending", 3.5), ("45%", 4.0),
        ("20 minute", 4.0), ("20 min", 3.8), ("10 minute", 4.0), ("15 second", 4.0),
        ("invalid file format", 4.0), ("invalid format", 4.0), ("15,000", 4.0),
        ("sandbox", 4.0), ("45 minute", 4.0), ("45 min", 4.0), ("cname", 4.0), ("dpa", 4.0),
        ("staging log", 4.0), ("weak password", 4.0), ("expired", 3.5),
        ("extra seat", 3.8), ("extra seats", 3.8), ("promo code", 3.8), ("coupon", 3.8),
        ("rate-limit", 3.8), ("partial search", 3.8), ("2 mb", 3.8), ("phishing", 3.5),
        ("onboarding", 3.8), ("training", 3.5), ("routing rule", 3.8), ("routing rules", 3.8),
        ("supervisor", 3.8), ("dropdown", 3.8), ("still active", 3.8),
    ],
    "low": [
        # English / shared
        ("no rush", 4.5), ("could you please share", 3.5), ("where can i change", 4.0),
        ("how to ", 3.8), ("clarification on", 4.0), ("clarify whether", 4.0),
        ("question about", 4.0), ("request for", 3.2), ("minor ui", 4.5),
        ("small cosmetic", 4.5), ("not blocking", 4.5), ("couldn't spot it in the docs", 4.2),
        ("is there a way", 3.8), ("do you have a reference", 4.0), ("do you publish", 4.0),
        ("how many days", 3.8), ("feature suggestion", 4.5), ("partnership inquiry", 4.2),
        ("positive feedback", 4.2), ("webinar invite", 4.2), ("case studies", 4.0),
        ("reporting templates", 4.2), ("soc2", 3.8), ("ip allowlist", 3.8), ("pgp key", 4.0),
        ("tls cipher", 4.0), ("retention policy", 3.8), ("mute desktop chime", 4.0),
        ("archive inactive", 4.0), ("merge two customer", 3.8), ("custom signature", 3.8),
        # Hindi Devanagari
        ("कैसे", 3.8), ("कहाँ", 3.8), ("जानकारी", 3.8), ("बताएं", 3.8),
        ("हल्की ui", 4.5), ("सवाल", 4.0), ("सुझाव", 4.2), ("सराहना", 4.5),
        ("वेबिनार", 4.2), ("केस स्टडी", 4.2), ("टेम्पलेट", 4.2), ("कीबोर्ड शॉर्टकट", 4.0),
        ("कितने दिन", 4.0), ("पुष्टि करें", 3.5), ("चाहिए", 1.8), ("तरीका", 3.8),
        ("पार्टनरशिप", 4.2), ("सीमित कैसे", 4.0), ("सिग्नेचर", 3.8), ("आर्काइव", 3.8),
        ("बदलना है", 3.8), ("जोड़ना है", 3.5), ("होता है", 3.2), ("मर्ज", 3.5),
        # Bangla Bengali
        ("কীভাবে", 3.8), ("কোথায়", 3.8), ("প্রশ্ন", 4.0), ("পরামর্শ", 4.2),
        ("খুব ভালো হয়েছে", 4.5), ("ওয়েবিনার", 4.2), ("কেস স্টাডি", 4.2),
        ("টেমপ্লেট", 4.2), ("শর্টকাট", 4.0), ("কতদিন", 4.0), ("নিশ্চিত করবেন", 3.5),
        ("বড় সমস্যা নয়", 4.5), ("নিয়ম জানতে", 4.0), ("পার্টনারশিপ", 4.2),
        ("সিগনেচার", 3.8), ("আর্কাইভ", 3.8), ("রিসেলার", 4.2),
        ("উপায় আছে কি", 4.0), ("জানাবেন", 3.8), ("পাওয়া যাবে কি", 4.0),
        # Hinglish / Banglish
        ("free hoke", 4.2), ("kahan hai", 3.8), ("kothay", 3.8), ("kivabe", 3.8),
        ("kaise karein", 3.8), ("hota hai kya", 4.0), ("thake ki", 4.0), ("ache ki", 4.0),
        ("chota sa ui", 4.5), ("choto ekta ui", 4.5), ("bas bata raha", 4.2),
        ("roadmap webinar", 4.2), ("case study", 4.2), ("excel template", 4.2),
        ("reseller", 4.2), ("sidebar design", 4.2), ("triage mode", 4.2),
        ("cheat sheet", 4.0), ("soc2", 3.8), ("pgp", 4.0), ("tls 1.1", 4.0),
        ("shortcut", 3.5), ("signature", 3.8), ("timezone", 3.8), ("archive", 3.8),
        ("badalna hai", 3.8), ("kahan se update", 4.0), ("confirm korben", 4.0),
        ("confirm kar do", 4.0), ("ashe ki", 3.8), ("jay ki", 3.8), ("sakte hain kya", 4.0),
        ("hoga kya", 3.8), ("milega kya", 4.0), ("milegi kya", 4.0), ("pabo ki", 4.0),
    ],
}


@dataclass
class ClassificationResult:
    detected_language: str
    detected_script: str
    category: str
    urgency: str
    confidence_score: float
    provider: str = "hybrid_local"

    def to_dict(self) -> dict:
        return {
            "detected_language": self.detected_language,
            "detected_script": self.detected_script,
            "category": self.category,
            "urgency": self.urgency,
            "confidence_score": self.confidence_score,
        }


def detect_script(text: str) -> str:
    """Detect script via Unicode block analysis for Devanagari, Bengali, and Latin."""
    dev_chars = 0
    ben_chars = 0
    for ch in text:
        code = ord(ch)
        if 0x0900 <= code <= 0x097F:
            dev_chars += 1
        elif 0x0980 <= code <= 0x09FF:
            ben_chars += 1

    latin_tokens = re.findall(r"[A-Za-z]+", text)
    prose_latin_chars = sum(
        len(tok)
        for tok in latin_tokens
        if tok.lower() not in TECH_ACRONYMS and not tok.isupper()
    )

    if dev_chars >= 6 and ben_chars >= 6:
        return "mixed"

    if dev_chars >= 8:
        if prose_latin_chars > dev_chars * 0.9 and prose_latin_chars >= 20:
            return "mixed"
        return "devanagari"

    if ben_chars >= 8:
        if prose_latin_chars > ben_chars * 0.9 and prose_latin_chars >= 20:
            return "mixed"
        return "bengali"

    if dev_chars > 0 or ben_chars > 0:
        return "mixed"

    return "latin"


def detect_language(text: str, script: Optional[str] = None) -> Tuple[str, float]:
    """Detect language across en, hi, bn, hinglish, and banglish."""
    resolved_script = script or detect_script(text)
    if resolved_script == "devanagari":
        return "hi", 0.98
    if resolved_script == "bengali":
        return "bn", 0.98
    if resolved_script == "mixed":
        dev_count = sum(1 for ch in text if 0x0900 <= ord(ch) <= 0x097F)
        ben_count = sum(1 for ch in text if 0x0980 <= ord(ch) <= 0x09FF)
        if dev_count > ben_count:
            return "hi", 0.85
        if ben_count > dev_count:
            return "bn", 0.85

    lowered = text.lower()
    words = re.findall(r"[a-z]+", lowered)
    alnum_tokens = re.findall(r"\b\d+(?:jon|ta|bar|tey|to)\b", lowered)

    hi_score = 0.0
    bn_score = 0.0

    for w in words:
        if w in HINGLISH_LEXICON:
            hi_score += HINGLISH_LEXICON[w]
        if w in BANGLISH_LEXICON:
            bn_score += BANGLISH_LEXICON[w]

    # Numeric-classifier Banglish tokens (e.g., 2jon, 5ta, 4bar)
    bn_score += len(alnum_tokens) * 3.5

    if hi_score >= 3.0 and hi_score > bn_score * 1.1:
        margin = min(1.0, (hi_score - bn_score) / max(hi_score, 1.0))
        return "hinglish", min(0.97, 0.78 + 0.18 * margin)

    if bn_score >= 3.0 and bn_score > hi_score * 1.1:
        margin = min(1.0, (bn_score - hi_score) / max(bn_score, 1.0))
        return "banglish", min(0.97, 0.78 + 0.18 * margin)

    if hi_score >= 3.0 or bn_score >= 3.0:
        if hi_score >= bn_score:
            return "hinglish", 0.72
        return "banglish", 0.72

    if len(words) < 3:
        return "en", 0.60

    return "en", 0.92


def _score_patterns(text: str, table: Dict[str, List[Tuple[str, float]]]) -> Dict[str, float]:
    lowered = text.lower()
    scores: Dict[str, float] = {k: 0.0 for k in table}
    for label, patterns in table.items():
        total = 0.0
        for pat, weight in patterns:
            if pat.isascii() and len(pat) <= 5 and pat.isalpha():
                # Match short ASCII keywords on word boundaries to avoid substring collisions
                if re.search(rf"\b{re.escape(pat)}\b", lowered):
                    total += weight
            else:
                if pat in lowered:
                    total += weight
        scores[label] = total
    return scores


def _pick_best_with_confidence(
    scores: Dict[str, float],
    default_label: str,
    text_length: int,
) -> Tuple[str, float, bool]:
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_label, best_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0

    if best_score <= 0.0:
        # Very short or completely uninformative text -> low confidence for Triage
        return default_label, (0.42 if text_length >= 12 else 0.30), False

    margin = best_score - second_score
    strength_factor = min(1.0, best_score / 5.5)
    margin_factor = min(1.0, margin / max(best_score, 1.0))

    # Calibrated confidence: clear matches >= 0.80, ambiguous/weak < 0.75
    confidence = 0.52 + (0.28 * strength_factor) + (0.19 * margin_factor)
    if text_length < 15:
        confidence = min(confidence, 0.62)
    elif best_score < 2.5:
        confidence = min(confidence, 0.68)

    return best_label, round(min(0.99, max(0.20, confidence)), 2), True


def classify_local(subject: str, body: str) -> ClassificationResult:
    """Deterministic offline hybrid Unicode + multilingual lexicon classifier."""
    combined = f"{subject.strip()}\n{body.strip()}".strip()
    script = detect_script(combined)
    language, lang_conf = detect_language(combined, script=script)

    cat_scores = _score_patterns(combined, CATEGORY_PATTERNS)
    urg_scores = _score_patterns(combined, URGENCY_PATTERNS)

    category, cat_conf, has_cat_signal = _pick_best_with_confidence(
        cat_scores, default_label="other", text_length=len(combined)
    )
    urgency, urg_conf, has_urg_signal = _pick_best_with_confidence(
        urg_scores, default_label="medium", text_length=len(combined)
    )

    if not has_cat_signal:
        overall_conf = round(min(0.62, max(0.25, (0.70 * cat_conf) + (0.30 * lang_conf))), 2)
    elif not has_urg_signal:
        # Clear category with implicit medium urgency should still route confidently
        overall_conf = round(min(0.96, max(0.25, (0.80 * cat_conf) + (0.20 * lang_conf))), 2)
    else:
        overall_conf = round(
            min(0.99, max(0.25, (0.60 * cat_conf) + (0.25 * urg_conf) + (0.15 * lang_conf))),
            2,
        )

    return ClassificationResult(
        detected_language=language,
        detected_script=script,
        category=category,
        urgency=urgency,
        confidence_score=overall_conf,
        provider="hybrid_local",
    )


def classify_ml_hybrid(subject: str, body: str) -> ClassificationResult:
    """Classify using trained 600-ticket TF-IDF+Softmax ML model combined with Unicode/lexical signals."""
    heuristic = classify_local(subject, body)
    ml_model = get_trained_ml_model()
    if ml_model is None:
        return heuristic

    combined = f"{subject.strip()}\n{body.strip()}".strip()
    ml_pred = ml_model.predict(subject, body)

    # Script comes reliably from Unicode blocks; language uses ML + Unicode confirmation
    script = heuristic.detected_script
    if script == "devanagari":
        language = "hi"
    elif script == "bengali":
        language = "bn"
    elif ml_pred.language_confidence >= 0.65 and ml_pred.matched_feature_count >= 3:
        language = ml_pred.detected_language
    else:
        language = heuristic.detected_language

    # Combine ML category/urgency probabilities with heuristic confidence on unseen phrasings
    if len(combined) < 15 or ml_pred.matched_feature_count < 2:
        category = heuristic.category
        urgency = heuristic.urgency
        confidence = min(0.60, heuristic.confidence_score, ml_pred.overall_confidence)
    elif ml_pred.category_confidence >= 0.65:
        category = ml_pred.category
        urgency = (
            ml_pred.urgency
            if ml_pred.urgency_confidence >= 0.55
            else heuristic.urgency
        )
        # Boost confidence when ML and heuristic agree; keep calibrated when only ML is confident
        if category == heuristic.category and heuristic.confidence_score >= 0.75:
            confidence = max(ml_pred.overall_confidence, round((ml_pred.overall_confidence + heuristic.confidence_score) / 2.0, 2))
        else:
            confidence = ml_pred.overall_confidence
    else:
        # Low ML margin -> consult heuristic; if both agree, combine cleanly
        category = heuristic.category
        urgency = heuristic.urgency
        if ml_pred.category == heuristic.category and heuristic.confidence_score >= 0.80:
            confidence = round((0.40 * ml_pred.overall_confidence) + (0.60 * heuristic.confidence_score), 2)
        else:
            confidence = round((0.45 * ml_pred.overall_confidence) + (0.55 * heuristic.confidence_score), 2)

    return ClassificationResult(
        detected_language=language,
        detected_script=script,
        category=category,
        urgency=urgency,
        confidence_score=round(min(0.99, max(0.20, confidence)), 2),
        provider="ml_model",
    )


def _try_gemini_classify(subject: str, body: str) -> Optional[ClassificationResult]:
    """Classify via Google Gemini Interactions REST API if GEMINI_API_KEY is configured."""
    settings = get_settings()
    api_key = settings.resolved_llm_api_key
    if not api_key:
        return None

    endpoint = settings.llm_endpoint or "https://generativelanguage.googleapis.com/v1beta/interactions"
    primary_model = settings.llm_model or "gemini-3.5-flash-lite"
    candidate_models = [primary_model]
    for fallback_m in ("gemini-3.5-flash-lite", "gemini-3.6-flash"):
        if fallback_m not in candidate_models:
            candidate_models.append(fallback_m)

    schema = {
        "type": "object",
        "properties": {
            "detected_language": {
                "type": "string",
                "enum": list(VALID_LANGUAGES),
            },
            "detected_script": {
                "type": "string",
                "enum": list(VALID_SCRIPTS),
            },
            "category": {
                "type": "string",
                "enum": list(VALID_CATEGORIES),
            },
            "urgency": {
                "type": "string",
                "enum": list(VALID_URGENCIES),
            },
            "confidence_score": {
                "type": "number",
                "minimum": 0.0,
                "maximum": 1.0,
            },
        },
        "required": [
            "detected_language",
            "detected_script",
            "category",
            "urgency",
            "confidence_score",
        ],
    }

    system_instruction = (
        "You are Cehpoint's multilingual support ticket classifier. "
        "Analyze the ticket subject and body (which may be in English, Hindi Devanagari, "
        "Bangla Bengali, romanised Hinglish, or romanised Banglish) and classify language, "
        "script, category, urgency, and calibrated confidence_score (0.0-1.0). "
        "If the message is vague, gibberish, or too short to classify reliably, return confidence_score < 0.70."
    )

    parsed = None
    # Support native Gemini Interactions API or OpenAI-compatible endpoints
    if "generativelanguage.googleapis.com" in endpoint and endpoint.endswith("/interactions"):
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": "2026-05-20",
        }
        for model_name in candidate_models:
            payload = {
                "model": model_name,
                "system_instruction": system_instruction,
                "input": f"Subject: {subject}\n\nBody: {body}",
                "store": False,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
            }
            try:
                with httpx.Client(timeout=8.0) as client:
                    resp = client.post(endpoint, headers=headers, json=payload)
                    if resp.status_code in (429, 503):
                        continue
                    resp.raise_for_status()
                    data = resp.json()

                text_out = None
                for step in reversed(data.get("steps", [])):
                    if step.get("type") == "model_output":
                        for part in step.get("content", []):
                            if part.get("type") == "text" and part.get("text"):
                                text_out = part["text"]
                                break
                    if text_out:
                        break
                if text_out:
                    parsed = json.loads(text_out)
                    break
            except Exception:
                continue
        if parsed is None:
            return None
    else:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        payload = {
            "model": primary_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": f"Subject: {subject}\n\nBody: {body}"},
            ],
        }
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            parsed = json.loads(data["choices"][0]["message"]["content"])
        except Exception:
            return None

    try:
        lang = str(parsed["detected_language"]).lower()
        script = str(parsed["detected_script"]).lower()
        category = str(parsed["category"]).lower()
        urgency = str(parsed["urgency"]).lower()
        conf = float(parsed["confidence_score"])
    except (KeyError, TypeError, ValueError):
        return None

    if (
        lang not in VALID_LANGUAGES
        or script not in VALID_SCRIPTS
        or category not in VALID_CATEGORIES
        or urgency not in VALID_URGENCIES
    ):
        return None

    return ClassificationResult(
        detected_language=lang,
        detected_script=script,
        category=category,
        urgency=urgency,
        confidence_score=round(min(1.0, max(0.0, conf)), 2),
        provider="gemini_ai",
    )


def classify_ticket(
    subject: str,
    body: str,
    *,
    allow_llm: bool = True,
) -> ClassificationResult:
    """Classify a ticket using Gemini AI (if API key configured) + trained ML model."""
    ml_result = classify_ml_hybrid(subject, body)
    if allow_llm:
        gemini_result = _try_gemini_classify(subject, body)
        if gemini_result is not None:
            # Blend AI semantic judgment with trained ML confidence calibration
            if gemini_result.category == ml_result.category:
                blended_conf = max(gemini_result.confidence_score, ml_result.confidence_score)
            else:
                blended_conf = gemini_result.confidence_score
            return ClassificationResult(
                detected_language=gemini_result.detected_language,
                detected_script=gemini_result.detected_script,
                category=gemini_result.category,
                urgency=gemini_result.urgency,
                confidence_score=round(min(1.0, max(0.0, blended_conf)), 2),
                provider="gemini_ai+ml",
            )
    return ml_result
