from __future__ import annotations

import json
from typing import Dict, List, Optional, Tuple

import httpx

from app.config import get_settings
from app.models import Ticket

LANGUAGE_INSTRUCTIONS: Dict[str, str] = {
    "en": "Natural, concise, polite professional English.",
    "hi": "Polite, natural Hindi written strictly in Devanagari script (हिन्दी). Use standard Unicode Devanagari.",
    "bn": "Polite, natural Bangla written strictly in Bengali script (বাংলা). Use standard Unicode Bengali.",
    "hinglish": (
        "Natural conversational Hinglish written strictly in Latin/Roman script "
        "(e.g., 'Namaste {name}, aapki payment details check kar rahe hain...'). Do NOT use Devanagari."
    ),
    "banglish": (
        "Natural conversational Banglish written strictly in Latin/Roman script "
        "(e.g., 'Nomoshkar {name}, apnar account-er issue-ti amra check korchi...'). Do NOT use Bengali script."
    ),
}

FALLBACK_TEMPLATES: Dict[str, Dict[str, str]] = {
    "en": {
        "billing": (
            "Hello {first_name},\n\n"
            "Thank you for contacting Cehpoint Support regarding ticket {ticket_number}. "
            "Our billing team is reviewing your payment and subscription status right now. "
            "If you have a transaction reference or UTR number, please reply with it so we can expedite the verification and update your account promptly."
        ),
        "technical": (
            "Hello {first_name},\n\n"
            "Thank you for reporting this issue under ticket {ticket_number}. "
            "Our engineering team is investigating the error logs and reproducing the behavior you described. "
            "We will share an update shortly—if you can share any timestamps or screenshots, that will help us resolve it faster."
        ),
        "security_incident": (
            "Hello {first_name},\n\n"
            "We have escalated ticket {ticket_number} to our Security Incident team on priority. "
            "As an immediate precaution, we are auditing recent sessions and access logs on your workspace. "
            "Please rotate any active API keys or passwords you suspect may be exposed and confirm if you see any unfamiliar devices."
        ),
        "account": (
            "Hello {first_name},\n\n"
            "Thank you for reaching out regarding your account access on ticket {ticket_number}. "
            "Our team is checking your login, 2FA/OTP delivery, and workspace permissions now and will update you shortly with the next step to restore normal access."
        ),
        "other": (
            "Hello {first_name},\n\n"
            "Thank you for contacting Cehpoint Support (ticket {ticket_number}). "
            "We have received your message and our team is reviewing your request. "
            "We will follow up with a detailed response shortly."
        ),
    },
    "hi": {
        "billing": (
            "नमस्ते {first_name} जी,\n\n"
            "Cehpoint सपोर्ट से संपर्क करने के लिए धन्यवाद (टिकट: {ticket_number})। "
            "हमारी बिलिंग टीम आपके भुगतान और सब्सक्रिप्शन की स्थिति की तुरंत जांच कर रही है। "
            "यदि आपके पास ट्रांज़ैक्शन आईडी या UTR नंबर है, तो कृपया साझा करें ताकि हम इसे जल्दी से ठीक कर सकें।"
        ),
        "technical": (
            "नमस्ते {first_name} जी,\n\n"
            "टिकट {ticket_number} में समस्या बताने के लिए धन्यवाद। "
            "हमारी तकनीकी टीम सर्वर लॉग और इस एरर की जांच कर रही है। "
            "यदि संभव हो तो कृपया एरर का समय या स्क्रीनशॉट साझा करें, हम जल्द ही आपको अपडेट देंगे।"
        ),
        "security_incident": (
            "नमस्ते {first_name} जी,\n\n"
            "हमने आपका टिकट {ticket_number} प्राथमिकता के साथ हमारी सुरक्षा टीम को भेज दिया है। "
            "एहतियात के तौर पर हम आपके अकाउंट के लॉगिन और सेशन की जांच कर रहे हैं। "
            "कृपया संदिग्ध पासवर्ड या API कुंजी तुरंत बदलें और हमें किसी भी अनजान गतिविधि की पुष्टि करें।"
        ),
        "account": (
            "नमस्ते {first_name} जी,\n\n"
            "टिकट {ticket_number} के संबंध में संपर्क करने के लिए धन्यवाद। "
            "हमारी टीम आपके अकाउंट लॉगिन, OTP और अनुमतियों की जांच कर रही है और जल्द ही समाधान साझा करेगी।"
        ),
        "other": (
            "नमस्ते {first_name} जी,\n\n"
            "Cehpoint सपोर्ट (टिकट: {ticket_number}) में आपका स्वागत है। "
            "हमें आपका संदेश प्राप्त हो गया है और हमारी टीम इसकी समीक्षा कर रही है। हम जल्द ही आपको विस्तृत उत्तर देंगे।"
        ),
    },
    "bn": {
        "billing": (
            "নমস্কার {first_name},\n\n"
            "Cehpoint সাপোর্টে যোগাযোগ করার জন্য ধন্যবাদ (টিকিট: {ticket_number})। "
            "আমাদের বিলিং টিম আপনার পেমেন্ট এবং সাবস্ক্রিপশন স্ট্যাটাস এখনই যাচাই করছে। "
            "আপনার কাছে ট্রানজ্যাকশন আইডি বা UTR নম্বর থাকলে অনুগ্রহ করে শেয়ার করুন যাতে আমরা দ্রুত সমাধান করতে পারি।"
        ),
        "technical": (
            "নমস্কার {first_name},\n\n"
            "টিকিট {ticket_number}-এ সমস্যাটি জানানোর জন্য ধন্যবাদ। "
            "আমাদের টেকনিক্যাল টিম সার্ভার লগ ও এররটি পরীক্ষা করছে। "
            "সম্ভব হলে এররের সময় বা স্ক্রিনশট পাঠালে আমরা আরও দ্রুত সমাধান দিতে পারব।"
        ),
        "security_incident": (
            "নমস্কার {first_name},\n\n"
            "আমরা আপনার টিকিট {ticket_number} সর্বোচ্চ অগ্রাধিকার দিয়ে সিকিউরিটি টিমের কাছে পাঠিয়েছি। "
            "সতর্কতামূলক ব্যবস্থা হিসেবে আমরা আপনার অ্যাকাউন্টের সাম্প্রতিক লগইন ও সেশন পরীক্ষা করছি। "
            "অনুগ্রহ করে আপনার পাসওয়ার্ড ও API কী পরিবর্তন করুন এবং অচেনা কোনো ডিভাইস দেখলে জানান।"
        ),
        "account": (
            "নমস্কার {first_name},\n\n"
            "টিকিট {ticket_number} নিয়ে যোগাযোগ করার জন্য ধন্যবাদ। "
            "আমরা আপনার লগইন, OTP এবং অ্যাকাউন্ট পারমিশন যাচাই করছি এবং শীঘ্রই পরবর্তী আপডেট জানাব।"
        ),
        "other": (
            "নমস্কার {first_name},\n\n"
            "Cehpoint সাপোর্টে লেখার জন্য ধন্যবাদ (টিকিট: {ticket_number})। "
            "আপনার বার্তাটি আমরা পেয়েছি এবং আমাদের টিম বিষয়টি পর্যালোচনা করছে। খুব শীঘ্রই আপনাকে জানাব।"
        ),
    },
    "hinglish": {
        "billing": (
            "Namaste {first_name},\n\n"
            "Ticket {ticket_number} ke liye Cehpoint Support se contact karne ke liye shukriya. "
            "Humari billing team aapki payment aur subscription details abhi check kar rahi hai. "
            "Agar aapke paas transaction ID ya UTR number hai toh please share karein taaki hum jaldi verify karke update kar sakein."
        ),
        "technical": (
            "Namaste {first_name},\n\n"
            "Ticket {ticket_number} par yeh issue report karne ke liye shukriya. "
            "Humari engineering team error logs check karke problem reproduce kar rahi hai. "
            "Agar ho sake toh exact time ya screenshot share karein, hum aapko jald update denge."
        ),
        "security_incident": (
            "Namaste {first_name},\n\n"
            "Humne aapka ticket {ticket_number} priority par Security team ko escalate kar diya hai. "
            "Turant safety ke liye hum aapke workspace ke recent sessions aur login logs audit kar rahe hain. "
            "Please apna password aur koi bhi active API keys turant rotate kar lein aur batayein agar koi unknown device dikh raha ho."
        ),
        "account": (
            "Namaste {first_name},\n\n"
            "Ticket {ticket_number} par message karne ke liye shukriya. "
            "Hum aapka login access, OTP delivery aur role permissions check kar rahe hain aur jald hi aage ka step share karenge."
        ),
        "other": (
            "Namaste {first_name},\n\n"
            "Cehpoint Support (ticket {ticket_number}) mein aapka message mil gaya hai. "
            "Humari team aapki request review kar rahi hai aur aapko jald hi detail mein reply degi."
        ),
    },
    "banglish": {
        "billing": (
            "Nomoshkar {first_name},\n\n"
            "Ticket {ticket_number} niye Cehpoint Support e jogajog korar jonne dhonnobad. "
            "Amader billing team apnar payment ar subscription status ekhoni check korche. "
            "Apnar kache transaction ID ba UTR number thakle please share korun jate amra taratari verify kore update korte pari."
        ),
        "technical": (
            "Nomoshkar {first_name},\n\n"
            "Ticket {ticket_number} e ei technical issue ta jananor jonne dhonnobad. "
            "Amader engineering team server logs check kore problem ta dekhche. "
            "Somoy ba screenshot thakle ektu pathaben, amra khub taratari update janabo."
        ),
        "security_incident": (
            "Nomoshkar {first_name},\n\n"
            "Amra apnar ticket {ticket_number} priority diye Security team ke escalate korechi. "
            "Sotorkota hisebe amra apnar account er recent login ar session logs audit korchi. "
            "Please ekhoni password ar API key change korun ar ojana kono device dekhle amader janan."
        ),
        "account": (
            "Nomoshkar {first_name},\n\n"
            "Ticket {ticket_number} niye lekhar jonne dhonnobad. "
            "Amra apnar login, OTP ar account permission check korchi—khub taratari poroborti step janabo."
        ),
        "other": (
            "Nomoshkar {first_name},\n\n"
            "Cehpoint Support (ticket {ticket_number}) e apnar message peye gechi. "
            "Amader team bishoyti review korche ebong khub taratari apnake detail e janabe."
        ),
    },
}


def _normalize_language(lang: Optional[str]) -> str:
    if not lang:
        return "en"
    key = lang.strip().lower()
    mapping = {
        "english": "en",
        "hindi": "hi",
        "bangla": "bn",
        "bengali": "bn",
    }
    normalized = mapping.get(key, key)
    return normalized if normalized in LANGUAGE_INSTRUCTIONS else "en"


def _build_fallback_draft(ticket: Ticket, language: str) -> str:
    first_name = (ticket.customer_name or "there").strip().split()[0]
    cat = (ticket.category or "other").lower()
    lang_bank = FALLBACK_TEMPLATES.get(language, FALLBACK_TEMPLATES["en"])
    template = lang_bank.get(cat, lang_bank["other"])
    return template.format(first_name=first_name, ticket_number=ticket.ticket_number)


def _format_thread_context(ticket: Ticket) -> str:
    lines: List[str] = []
    for m in ticket.messages:
        if m.sender_type == "system":
            continue
        tag = "INTERNAL STAFF NOTE (private context only)" if m.is_internal_note else m.sender_type.upper()
        lines.append(f"[{tag}]: {m.body.strip()}")
    return "\n".join(lines[-12:])


def _try_llm_draft(ticket: Ticket, language: str) -> Optional[str]:
    settings = get_settings()
    api_key = settings.resolved_llm_api_key
    endpoint = settings.llm_endpoint
    if not api_key or not endpoint:
        return None

    lang_rule = LANGUAGE_INSTRUCTIONS.get(language, LANGUAGE_INSTRUCTIONS["en"])
    lang_rule = lang_rule.replace("{name}", (ticket.customer_name or "there").split()[0])

    system_instruction = (
        "You are a senior customer support specialist at Cehpoint. "
        "Draft a clear, helpful, empathetic, concise customer reply for the support agent to review before sending. "
        f"CRITICAL LANGUAGE REQUIREMENT: Write the entire reply ONLY in {language} — {lang_rule} "
        "Do not leak internal system notes or mention internal triage scores. "
        "Return ONLY the reply text ready to send to the customer (no markdown fences, no preamble)."
    )

    prompt = (
        f"Ticket Number: {ticket.ticket_number}\n"
        f"Customer Name: {ticket.customer_name}\n"
        f"Category: {ticket.category or 'general'}\n"
        f"Urgency: {ticket.urgency or 'medium'}\n"
        f"Detected Language/Script: {language} / {ticket.detected_script or 'latin'}\n"
        f"Subject: {ticket.subject}\n\n"
        f"Conversation History:\n{_format_thread_context(ticket)}"
    )

    if "generativelanguage.googleapis.com" in endpoint and endpoint.endswith("/interactions"):
        primary_model = settings.llm_model or "gemini-3.5-flash-lite"
        candidates = [primary_model]
        for fb in ("gemini-3.5-flash-lite", "gemini-3.6-flash"):
            if fb not in candidates:
                candidates.append(fb)

        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": "2026-05-20",
        }
        for model_name in candidates:
            payload = {
                "model": model_name,
                "system_instruction": system_instruction,
                "input": prompt,
                "store": False,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "reply_text": {
                                "type": "string",
                                "description": f"Support reply strictly in {language}",
                            }
                        },
                        "required": ["reply_text"],
                    },
                },
            }
            try:
                with httpx.Client(timeout=10.0) as client:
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
                    reply_text = str(parsed.get("reply_text", "")).strip()
                    if reply_text:
                        return reply_text
            except Exception:
                continue
        return None

    # OpenAI-compatible fallback endpoint
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": settings.llm_model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": prompt},
        ],
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = str(data["choices"][0]["message"]["content"]).strip()
        return text or None
    except Exception:
        return None


def generate_reply_draft(
    ticket: Ticket, *, allow_llm: bool = True
) -> Tuple[str, str, str]:
    """Generate an editable multilingual support reply draft.

    Returns (draft_text, normalized_language, source) where source is 'llm' or 'fallback'.
    """
    language = _normalize_language(ticket.detected_language)
    if allow_llm:
        llm_draft = _try_llm_draft(ticket, language)
        if llm_draft:
            return llm_draft, language, "llm"

    return _build_fallback_draft(ticket, language), language, "fallback"
