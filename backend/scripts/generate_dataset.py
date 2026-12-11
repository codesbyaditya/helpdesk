"""Reproducible generator for 600 labelled multilingual support tickets.

Generates /data/synthetic_tickets.json evenly distributed across:
- 5 languages/scripts (120 each): english/latin, hindi/devanagari, bangla/bengali,
  hinglish/latin, banglish/latin
- 5 categories (120 each): billing, technical, security_incident, account, other
- 4 urgency levels (150 each): low, medium, high, critical

Usage:
    python -m scripts.generate_dataset
"""

from __future__ import annotations

import json
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / "data" / "synthetic_tickets.json"

LANGUAGES: List[Tuple[str, str]] = [
    ("english", "latin"),
    ("hindi", "devanagari"),
    ("bangla", "bengali"),
    ("hinglish", "latin"),
    ("banglish", "latin"),
]

CATEGORIES = ["billing", "technical", "security_incident", "account", "other"]
URGENCIES = ["low", "medium", "high", "critical"]

NAMES_BY_REGION = {
    "english": [
        "Aarav Mehta", "Riya Kapoor", "Vikram Nair", "Sneha Kulkarni",
        "Daniel Carter", "Priya Menon", "Karan Malhotra", "Ananya Iyer",
        "Rohan Deshmukh", "Meera Krishnan", "Nikhil Joshi", "Kavya Rao",
    ],
    "hindi": [
        "राहुल शर्मा", "अंजलि वर्मा", "अमित कुमार", "पूजा गुप्ता",
        "विवेक तिवारी", "नेहा सिंह", "सौरभ मिश्रा", "प्रिया यादव",
        "मनीष अग्रवाल", "कविता चौहान", "दीपक पांडे", "स्वाति जैन",
    ],
    "bangla": [
        "অনির্বাণ চ্যাটার্জি", "সৌমিতা সেন", "সুব্রত দাস", "তানিয়া মুখার্জি",
        "অর্ক বসু", "সায়নী ঘোষ", "দেবজিৎ রায়", "রিতুপর্ণা ব্যানার্জি",
        "কৌশিক সরকার", "মৌমিতা পাল", "সন্দীপ ভট্টাচার্য", "শ্রেয়া মিত্র",
    ],
    "hinglish": [
        "Raghav Verma", "Simran Kaur", "Harsh Patel", "Nidhi Tiwari",
        "Mohit Bansal", "Shruti Saxena", "Aditya Dubey", "Pooja Sharma",
        "Tushar Jain", "Komal Mishra", "Varun Chauhan", "Divya Gupta",
    ],
    "banglish": [
        "Subham Chatterjee", "Arpita Sen", "Sayan Mukherjee", "Ankita Das",
        "Ritwik Bose", "Debolina Ghosh", "Sourav Roy", "Poulomi Banerjee",
        "Tanmoy Sarkar", "Srijita Paul", "Arijit Bhattacharjee", "Madhumita Mitra",
    ],
}

ROMAN_NAMES_POOL = [
    "aarav.mehta", "riya.kapoor", "vikram.nair", "rahul.sharma", "anjali.verma",
    "anirban.chatterjee", "soumita.sen", "subham.das", "arpita.ghosh", "raghav.patel",
    "simran.kaur", "sayan.mukherjee", "neha.singh", "amit.kumar", "ritwik.bose",
    "priya.menon", "karan.malhotra", "tanya.roy", "sourav.paul", "nidhi.tiwari",
]

EMAIL_DOMAINS = [
    "gmail.com", "outlook.com", "cehpoint-client.in", "zoho.in", "yahoo.co.in", "company.co"
]

PLANS = ["Starter", "Growth", "Pro", "Enterprise"]
AMOUNTS = ["499", "999", "1,499", "2,499", "4,999", "9,999", "14,999"]
PAYMENT_METHODS = ["UPI", "HDFC Debit Card", "ICICI NetBanking", "Razorpay", "Visa Credit Card", "PhonePe"]
ENDPOINTS = ["/v1/webhooks", "/v2/auth/token", "/v1/tickets/export", "/api/billing/checkout", "/v1/analytics/query"]
HTTP_CODES = ["500", "502", "503", "504", "429", "403"]
CITIES = ["Mumbai", "Delhi", "Kolkata", "Bengaluru", "Pune", "Hyderabad", "Siliguri", "Jaipur"]
DEVICES = ["Unknown Windows PC", "Unrecognized Android", "Chrome on Linux (Russia)", "Firefox on macOS (Singapore)"]


# 6 distinct scenario templates per (language, category, urgency) -> 5 * 5 * 4 * 6 = 600 unique scenarios
TEMPLATES: Dict[Tuple[str, str, str], List[Tuple[str, str]]] = {
    # ---------------- ENGLISH ----------------
    ("english", "billing", "low"): [
        ("Need GST invoice copy for {inv}", "Hi team, could you please share the PDF tax invoice for {inv} with our updated GSTIN? No rush, needed for monthly accounting."),
        ("How to update billing contact email", "Hello, we would like future invoices for our {plan} workspace to be sent to finance@ rather than my personal email. Where can I change this?"),
        ("Clarification on annual plan discount", "Hi, we are considering switching from monthly to annual billing on the {plan} tier. Does the 20% discount apply automatically on renewal?"),
        ("Receipt format for {inv}", "Could you confirm if your receipts include HSN/SAC codes? We need that for our internal audit records for {inv}."),
        ("Question about unused seat credits", "We removed two team members mid-cycle last week. Will the prorated credit apply toward next month's {plan} invoice?"),
        ("Request for vendor registration form", "Our procurement team needs your bank details and PAN/GST certificate for vendor onboarding before next quarter's renewal."),
    ],
    ("english", "billing", "medium"): [
        ("Invoice {inv} shows wrong company address", "Hi support, our billing address changed last month, but {inv} still shows the old office address. Can you regenerate it?"),
        ("Unable to download receipt for INR {amt}", "When I click Download PDF on invoice {inv} paid via {pay}, the browser returns a blank page. Please send the copy."),
        ("Promo code did not apply on {plan} upgrade", "I upgraded to {plan} today and entered the partner code, yet I was billed the full INR {amt}. Can you check and adjust?"),
        ("Card update failing with validation error", "I am trying to replace our expiring corporate card with a new {pay} method, but the billing settings page keeps spinning."),
        ("Duplicate seat charge on {inv}", "Our team only has 8 active users, but invoice {inv} billed us for 10 seats. Please review our seat count and credit the difference."),
        ("Auto-pay mandate setup stuck", "We authorized the e-mandate through {pay} yesterday, yet the billing portal still says mandate pending."),
    ],
    ("english", "billing", "high"): [
        ("Charged INR {amt} twice for {inv}", "Hello, my {pay} account was debited twice for INR {amt} within two minutes while renewing our {plan} plan. Please refund the extra charge today."),
        ("Subscription downgraded despite successful {pay} payment", "We paid INR {amt} for {inv} this morning and have the bank UTR, but our workspace was downgraded to Free."),
        ("Overdue warning after wire transfer", "We completed the NEFT transfer for {inv} three days ago, yet we just received a suspension warning for tomorrow."),
        ("Payment failed but INR {amt} deducted", "During checkout via {pay}, the page timed out and said payment failed, but INR {amt} was debited from my bank account."),
        ("Cannot add urgent seats before client demo", "Our billing portal is rejecting all cards with a gateway error and we need 5 more {plan} seats active before 4 PM."),
        ("Incorrect international tax added to {inv}", "Our account is registered in {city}, India, yet invoice {inv} charged US sales tax on top of GST."),
    ],
    ("english", "billing", "critical"): [
        ("Production workspace suspended due to billing glitch", "Our entire {plan} workspace was locked 10 minutes ago claiming non-payment even though {inv} (INR {amt}) was paid last week. All agents are blocked!"),
        ("Unauthorized charge of INR {amt} on corporate card", "We just saw an unrecognized charge of INR {amt} from Cehpoint on our {pay} statement. Freeze billing and investigate immediately."),
        ("Enterprise checkout broken blocking live renewal", "Our contract expires in 2 hours and the payment portal throws a fatal error on {pay}. If it lapses our SLA integration stops."),
        ("Mass duplicate billing on {inv}", "Your system charged our account four times for INR {amt} each in the last hour. Stop recurring attempts and reverse immediately."),
        ("Billing API outage stopping customer payouts", "Every call to {ep} is returning {code} during live settlement windows. Urgent escalation needed."),
        ("Account locked right after INR {amt} payment", "Paid INR {amt} via {pay} and instead of activating {plan}, the whole organization got suspended."),
    ],
    ("english", "technical", "low"): [
        ("Minor UI overlap in ticket filter dropdown", "In Firefox on 1280px width, the status dropdown slightly overlaps the export button. Not blocking anything, just sharing feedback."),
        ("Documentation query on {ep} pagination", "Hi, does {ep} support cursor-based pagination or only page/limit parameters? Couldn't spot it in the docs."),
        ("Dark scrollbar appearance in audit log", "Small cosmetic note: the horizontal scrollbar on the audit table flickers slightly on Windows Chrome."),
        ("Webhook payload field description", "Can you clarify whether created_at in webhook payloads is always UTC ISO-8601?"),
        ("CSV export column order question", "Is there a way to customize which columns appear when exporting monthly ticket reports?"),
        ("Keyboard shortcut list request", "Do you have a reference sheet of keyboard shortcuts available in the agent workspace?"),
    ],
    ("english", "technical", "medium"): [
        ("CSV export stalls on large date ranges", "Whenever I export more than 30 days of tickets from the dashboard, the download stops at 45% and fails."),
        ("Webhook retries delayed by 20 minutes", "Events from {ep} are arriving in our listener 20 minutes late since yesterday afternoon."),
        ("Search bar not matching hyphenated IDs", "Searching for full ticket numbers works, but partial searches with hyphens return zero results intermittently."),
        ("Rate limit headers missing on {ep}", "Our integration reads X-RateLimit-Remaining from {ep}, and it disappeared after Tuesday's release."),
        ("Email attachment preview fails for PDFs", "Customer-uploaded PDFs over 2 MB show a broken preview icon instead of rendering inline, though downloading still works."),
        ("Slow query response on analytics page", "Loading the weekly queue breakdown takes 12-15 seconds now instead of under 2 seconds."),
    ],
    ("english", "technical", "high"): [
        ("API endpoint {ep} returning HTTP {code}", "Since 11:15 AM IST, roughly 40% of our requests to {ep} are failing with {code}. Please inspect server logs."),
        ("Inbound email webhook stopped syncing", "New customer emails are not creating tickets since early morning. Queue backlog is building up fast."),
        ("SSO SAML callback failing with 500 error", "Half of our support agents get a 500 error right after Okta redirects back to the workspace."),
        ("File upload service rejecting valid PNG/PDFs", "Customers cannot attach screenshots in the submission portal; every upload throws an unexpected storage error."),
        ("WebSocket live updates disconnected", "Agents have to hard-refresh the browser every minute because real-time ticket updates stopped pushing."),
        ("Database sync job stuck at 0% for 3 hours", "Our CRM connector has not synced any ticket statuses since 9 AM and shows queued indefinitely."),
    ],
    ("english", "technical", "critical"): [
        ("Complete outage: {ep} returning {code} for all traffic", "100% of production API requests to {ep} are failing with {code}. Our customer portal is completely down."),
        ("Dashboard white-screen crash on login", "Every agent in our {city} office sees a blank white screen and JS TypeError immediately after logging in."),
        ("Data corruption in exported customer payloads", "Ticket messages from another workspace briefly appeared in our export stream. Urgent engineering escalation required!"),
        ("Auth service throwing {code} blocking all logins", "Nobody in our 60-person support org can sign in right now. {ep} is timing out completely."),
        ("Memory leak crashing desktop client every 5 mins", "After today's update, the ticket table tab spikes to 4 GB RAM and crashes Chrome for all agents."),
        ("Critical webhook loop flooding our servers", "Your webhook dispatcher is firing the same payload 50 times per second to our endpoint and taking our API down."),
    ],
    ("english", "security_incident", "low"): [
        ("Question about SOC2 report availability", "Hi security team, can you share your latest SOC2 Type II summary under NDA for our annual vendor review?"),
        ("How to configure IP allowlist for agents", "We want to restrict agent logins to our {city} office VPN static IP. Where can we enable IP allowlisting?"),
        ("Request for data retention policy details", "Could you confirm how long deleted ticket attachments remain in encrypted backups?"),
        ("Clarification on TLS cipher suites supported", "Our security scanner asked whether TLS 1.1 is completely disabled on your API endpoints."),
        ("Inquiry about PGP key for security advisories", "Do you publish a PGP public key for receiving responsible disclosure reports?"),
        ("Audit log retention duration inquiry", "How many days of login and permission-change logs are retained on the {plan} tier?"),
    ],
    ("english", "security_incident", "medium"): [
        ("Suspicious spam tickets bypassing filter", "We received 15 phishing-style tickets from disposable domains containing disguised links. Please tighten spam filtering."),
        ("Former employee session still active", "We deactivated an agent account an hour ago, yet audit logs show an active API token still polling tickets."),
        ("Unfamiliar login alert from {city}", "One of our admins received a login notification from {city} using {dev} which they do not recognize."),
        ("Weak password policy noticed on portal", "It looks like newly invited users can still set 6-character passwords without special symbols. Can we enforce stricter rules?"),
        ("API key exposed in old staging log", "We rotated a read-only key that appeared in a staging log; please confirm old tokens are invalidated immediately."),
        ("Phishing email impersonating Cehpoint support", "A client forwarded an email claiming to be from Cehpoint billing asking for card verification. Attaching headers for review."),
    ],
    ("english", "security_incident", "high"): [
        ("Multiple brute-force attempts on admin account", "Our security monitor flagged 120 failed login attempts in 5 minutes against our primary admin email from foreign IPs."),
        ("Unauthorized API key created on workspace", "An unknown API key named 'sync-bot-99' appeared in our settings at 3 AM. We revoked it; please check access logs."),
        ("Potential XSS payload rendered in ticket subject", "A customer submitted a ticket with a script tag in the subject and it triggered an alert popup in an agent browser."),
        ("Suspicious bulk export triggered from {dev}", "Audit log shows someone exported 4,000 customer emails from {dev} outside business hours."),
        ("Webhook signing secret possibly leaked", "We suspect our webhook secret was committed to a public repo. Need emergency rotation and delivery audit."),
        ("Account takeover attempt via password reset flood", "Our CEO's account is receiving dozens of password reset emails and an unauthorized phone number change was attempted."),
    ],
    ("english", "security_incident", "critical"): [
        ("ACTIVE BREACH: Unauthorized admin access from {dev}", "Someone logged into our primary admin account from {dev}, disabled 2FA, and started exporting customer records. Lock workspace NOW!"),
        ("Ransomware / extortion message inside admin queue", "An attacker gained access via a compromised token and posted an extortion note while deleting queues. Immediate lockdown needed!"),
        ("Customer PII leak observed in public API response", "Calling {ep} without auth is returning other customers' email addresses right now. Treat as P0 security incident!"),
        ("Admin account hijacked and billing email changed", "Our owner account was compromised 15 minutes ago; attacker changed the recovery email and kicked out all other admins."),
        ("Malicious OAuth app connected to production workspace", "An unapproved OAuth app was authorized silently and is reading all security tickets. Revoke all sessions immediately."),
        ("Live credential stuffing attack taking down auth", "Thousands of login attempts per minute are hitting our workspace and two agent accounts appear compromised."),
    ],
    ("english", "account", "low"): [
        ("How to change workspace display name", "Hi, our company rebranded slightly and we want to update the workspace display name from Settings."),
        ("Adding a custom signature for agents", "Is there a way to set a default bilingual email signature for each agent profile?"),
        ("Request to merge two customer profiles", "One of our customers wrote from both their personal and work emails. Can we merge their ticket history?"),
        ("Updating timezone to IST across workspace", "All timestamps in my workspace currently show UTC; where do I set Asia/Kolkata as the default timezone?"),
        ("Notification sound preference inquiry", "Can agents mute desktop chime notifications for low-priority tickets while keeping alerts for critical ones?"),
        ("How to archive inactive support queues", "We have an old seasonal queue we no longer use. Is it better to rename or archive it?"),
    ],
    ("english", "account", "medium"): [
        ("Invite link expired before new agent accepted", "I invited a new agent yesterday, and the link says expired even though 24 hours have not passed. Please advise."),
        ("2FA SMS OTP arriving 10 minutes late", "Whenever I log in on a new browser, the SMS verification code arrives after it already expires."),
        ("Role permission mismatch for supervisor", "I assigned the Billing Supervisor role to a teammate, yet they still get permission denied when viewing invoices."),
        ("Unable to update primary email address", "When I try to change my profile email, I never receive the confirmation link on the new inbox."),
        ("Cannot remove deactivated user seat", "We removed an intern last week, but they still appear in the assignee dropdown on open tickets."),
        ("Profile avatar upload failing", "Uploading a standard 200KB JPEG photo to my agent profile gives an invalid file format error."),
    ],
    ("english", "account", "high"): [
        ("Locked out of admin account after phone reset", "I got a new phone and lost my authenticator app backup codes. Need urgent 2FA reset to manage team queues."),
        ("Account suspended mistakenly during verification", "Our newly created {plan} account was flagged and locked right after we imported our first batch of agents."),
        ("All agents logged out every 5 minutes", "Session cookies seem to expire immediately for our entire team, interrupting live customer replies."),
        ("Cannot transfer workspace ownership before leave", "Our current owner is leaving tomorrow and the ownership transfer button returns a 403 error."),
        ("OTP delivery completely failing on Jio/Airtel", "Multiple agents in {city} cannot log in because zero 2FA OTPs are arriving."),
        ("Agent accidentally lost admin permissions", "During a role edit, our only admin got downgraded to read-only agent and nobody can access Settings now."),
    ],
    ("english", "account", "critical"): [
        ("Entire organization locked out of workspace", "After toggling SSO enforcement, every single admin and agent is locked out with invalid tenant errors. Support desk is halted!"),
        ("Primary owner account deleted/disabled", "Our workspace owner account shows disabled and all API integrations tied to that user stopped immediately."),
        ("2FA blocking emergency incident response", "Our on-call security lead cannot get past the 2FA screen during a live customer outage. Need immediate identity recovery."),
        ("Workspace accidentally wiped or inaccessible", "When we log in, we are routed to a brand-new empty workspace instead of our live production organization."),
        ("SSO lockout affecting 45 support agents", "Every agent trying to clock in for the morning shift is blocked with 'Account not provisioned' error."),
        ("Mass account lock triggered by false fraud flag", "All 12 team accounts were locked simultaneously 5 minutes ago. Urgent manual reactivation needed."),
    ],
    ("english", "other", "low"): [
        ("Feature suggestion: keyboard triage mode", "Love the clean workspace! Would be great to have j/k navigation and single-key queue shortcuts in a future release."),
        ("Partnership inquiry from {city} IT agency", "Hello, we implement helpdesk systems for SMB clients in {city} and would like to learn about your reseller program."),
        ("Feedback on new queue sidebar design", "The updated queue list is very easy to scan. Just wanted to share positive feedback with the product team."),
        ("Request for product roadmap webinar invite", "We saw a mention of upcoming multilingual features—could we join the next customer preview call?"),
        ("Looking for case studies in fintech", "Our compliance team asked if you have public case studies of Indian fintech companies using Cehpoint."),
        ("General question about SLA reporting templates", "Do you provide sample Excel or Looker templates for presenting monthly SLA compliance to leadership?"),
    ],
    ("english", "other", "medium"): [
        ("Need migration guidance from Zendesk", "We are planning to move 15,000 historical tickets from Zendesk next month. Can you share your recommended import format?"),
        ("Clarification on Hindi and Bangla SLA support", "Does your enterprise onboarding include training our team on configuring custom routing rules for regional languages?"),
        ("Request for sandbox environment for QA", "Our dev team wants a non-production sandbox workspace to test webhook changes safely."),
        ("Training session request for 15 new agents", "We hired a new support batch in {city} and would like to schedule a 45-minute onboarding walkthrough."),
        ("Custom domain CNAME verification stuck", "We added the support.company.co CNAME record 6 hours ago, and the portal still says verification pending."),
        ("Requesting DPA signature for legal team", "Attached is our standard Data Processing Addendum. Could your legal team countersign and return it this week?"),
    ],
    ("english", "other", "high"): [
        ("Urgent migration blocker before contract cutover", "Our legacy helpdesk contract ends in 48 hours and our bulk JSON import failed halfway without clear error details."),
        ("Need urgent callback for enterprise RFP deadline", "We are submitting a final vendor evaluation tomorrow morning and need confirmation on on-prem deployment options."),
        ("Compliance audit deadline tomorrow", "Our external auditor needs signed confirmation of your data residency location in India by 10 AM tomorrow."),
        ("Custom domain SSL certificate expired", "Visiting our branded support portal shows a browser certificate warning to customers right now."),
        ("Account manager unreachable before renewal", "We have been trying to finalize our {plan} expansion before Friday's freeze and haven't heard back."),
        ("Data export needed urgently for legal hold", "We need a complete raw archive of tickets for a specific customer domain by end of day for a legal request."),
    ],
    ("english", "other", "critical"): [
        ("Portal SSL error blocking all customer submissions", "Customers visiting our custom support domain see 'Your connection is not private' and cannot submit urgent tickets!"),
        ("Legal/regulatory takedown notice urgent response", "We received a regulatory compliance notice requiring immediate coordination with your legal & trust team within 1 hour."),
        ("Go-live launch in 30 mins — sandbox stuck", "We are switching DNS to go live for 50,000 users in 30 minutes and domain routing is still stuck in provisioning."),
        ("Emergency executive escalation on SLA breach", "Our leadership needs an immediate incident call regarding repeated SLA misses over the past 2 hours."),
        ("Wrong tenant data imported during migration", "Our live import accidentally merged test tickets into our production queue. Need immediate rollback help!"),
        ("Critical press/PR inquiry regarding service status", "We need an official status confirmation immediately as customers are posting screenshots of portal errors."),
    ],

    # ---------------- HINDI (DEVANAGARI) ----------------
    ("hindi", "billing", "low"): [
        ("इनवॉइस {inv} की जीएसटी कॉपी चाहिए", "नमस्ते टीम, कृपया हमारे {plan} प्लान के इनवॉइस {inv} की जीएसटी पीडीएफ कॉपी भेज दें। अगले महीने की अकाउंटिंग के लिए चाहिए।"),
        ("बिलिंग ईमेल बदलने का तरीका बताएं", "कृपया बताएं कि हम हर महीने के इनवॉइस अपने अकाउंटेंट के ईमेल पर कैसे भेज सकते हैं?"),
        ("वार्षिक प्लान पर छूट की जानकारी", "हम मासिक से वार्षिक {plan} प्लान में बदलना चाहते हैं। क्या सालाना पेमेंट पर डिस्काउंट अपने आप लागू होगा?"),
        ("पुरानी रसीद डाउनलोड करने की जानकारी", "पिछले तिमाही की {inv} रसीद पोर्टल में कहाँ दिखेगी? ऑडिट के लिए जरूरी है।"),
        ("यूज़र सीट कम करने पर क्रेडिट नियम", "हमने पिछले हफ्ते 2 सीटें हटाई हैं। क्या बचे हुए दिनों का क्रेडिट अगले बिल में जुड़ेगा?"),
        ("नया जीएसटी नंबर जोड़ना है", "हमारी कंपनी का नया जीएसटी नंबर आ गया है, कृपया इसे आगामी इनवॉइस के लिए अपडेट करने की प्रक्रिया बताएं।"),
    ],
    ("hindi", "billing", "medium"): [
        ("इनवॉइस {inv} पर कंपनी का नाम गलत है", "सर, हमारे ताज़ा इनवॉइस {inv} में पुराना पता और नाम छपा है। कृपया सही विवरण के साथ दोबारा भेजें।"),
        ("{pay} से पेमेंट रसीद डाउनलोड नहीं हो रही", "INR {amt} का पेमेंट {pay} से हो गया, लेकिन डाउनलोड बटन दबाने पर खाली पेज खुल रहा है।"),
        ("प्रोमो कोड लगाने पर भी पूरा शुल्क कटा", "मैंने {plan} प्लान लेते समय कूपन कोड डाला था, फिर भी INR {amt} पूरा कट गया। कृपया जांच करें।"),
        ("नया कार्ड सेव करने में दिक्कत आ रही है", "बिलिंग सेटिंग्स में नया {pay} कार्ड जोड़ने की कोशिश कर रहा हूँ, पर सेव बटन काम नहीं कर रहा।"),
        ("सीट की संख्या गलत जुड़ गई है", "हमारे पास सिर्फ 6 एक्टिव एजेंट हैं, लेकिन बिल में 8 सीटों का चार्ज INR {amt} दिख रहा है।"),
        ("ऑटो-पे मैंडेट पेंडिंग दिखा रहा है", "कल {pay} से ई-मैंडेट अप्रूव कर दिया था, फिर भी डैशबोर्ड पर पेंडिंग लिखा आ रहा है।"),
    ],
    ("hindi", "billing", "high"): [
        ("मेरे खाते से INR {amt} दो बार कट गए हैं", "नमस्ते, {plan} रिन्यूअल करते समय {pay} से दो बार INR {amt} कट गए। कृपया आज ही एक ट्रांज़ैक्शन रिफंड करें।"),
        ("पेमेंट सफल होने के बाद भी प्लान फ्री हो गया", "सुबह {pay} से {inv} का भुगतान किया और बैंक से कटौती का मैसेज भी है, लेकिन अकाउंट फ्री प्लान पर चला गया।"),
        ("पैसे कट गए पर सब्सक्रिप्शन चालू नहीं हुआ", "{pay} से INR {amt} कट चुके हैं और स्क्रीन पर पेमेंट फेल्ड दिखा दिया। कृपया तुरंत एक्टिवेट करें।"),
        ("बैंक ट्रांसफर के बाद भी सस्पेंशन अलर्ट", "तीन दिन पहले NEFT से {inv} का भुगतान किया था, फिर भी कल अकाउंट बंद होने का ईमेल आया है।"),
        ("तुरंत नई सीटें खरीदने में गेटवे एरर", "आज शाम की ट्रेनिंग के लिए 5 नई सीटें जोड़नी हैं, लेकिन हर कार्ड पेमेंट फेल हो रहा है।"),
        ("गलत टैक्स जोड़कर बिल बन गया", "हमारा ऑफिस {city} में है, फिर भी {inv} पर अतिरिक्त विदेशी टैक्स जोड़ा गया है। कृपया आज सुधारें।"),
    ],
    ("hindi", "billing", "critical"): [
        ("पेमेंट करने के बावजूद पूरा वर्कस्पेस बंद हो गया", "हमने {inv} का INR {amt} भुगतान कर दिया है, फिर भी 10 मिनट पहले पूरा अकाउंट सस्पेंड कर दिया गया। सभी एजेंट काम नहीं कर पा रहे!"),
        ("कॉर्पोरेट कार्ड से बिना अनुमति INR {amt} कट गए", "हमारे {pay} स्टेटमेंट में Cehpoint के नाम से अनजान INR {amt} का चार्ज दिख रहा है। तुरंत बिलिंग रोकें और जांच करें!"),
        ("रिन्यूअल पोर्टल क्रैश होने से लाइव सेवा बंद होने वाली है", "हमारा कॉन्ट्रैक्ट 2 घंटे में खत्म हो रहा है और {pay} चेकआउट पेज एरर दे रहा है। कृपया तुरंत मदद करें।"),
        ("एक घंटे में चार बार INR {amt} कट गया", "सिस्टम की गलती से हमारे खाते से चार बार {amt} रुपये कट चुके हैं। तुरंत ऑटो-डेबिट बंद करें।"),
        ("बिलिंग API {code} एरर दे रहा है", "लाइव सेटलमेंट के समय {ep} लगातार {code} एरर दे रहा है, ग्राहकों के भुगतान अटक गए हैं।"),
        ("INR {amt} पेमेंट के तुरंत बाद अकाउंट ब्लॉक", "{pay} से {amt} रुपये भरते ही {plan} एक्टिव होने के बजाय पूरी कंपनी का लॉगिन बंद हो गया।"),
    ],
    ("hindi", "technical", "low"): [
        ("टिकट लिस्ट के फ़िल्टर में हल्की UI गड़बड़ी", "छोटी स्क्रीन पर स्टेटस ड्रॉपडाउन एक्सपोर्ट बटन के ऊपर थोड़ा आ जाता है। काम चल रहा है, बस सूचना दे रहा हूँ।"),
        ("{ep} के पेजिनेशन के बारे में सवाल", "क्या {ep} में कर्सर-बेस्ड पेजिनेशन सपोर्ट है? डॉक्यूमेंटेशन में साफ नहीं दिखा।"),
        ("ऑडिट लॉग टेबल के स्क्रॉलबार का सुझाव", "विंडोज़ क्रोम पर टेबल का नीचे वाला स्क्रॉलबार थोड़ा हिलता है।"),
        ("वेबहुक टाइमस्टैम्प फॉर्मेट की पुष्टि", "कृपया बताएं कि वेबहुक में created_at हमेशा UTC समय में आता है या IST में?"),
        ("CSV एक्सपोर्ट में कॉलम क्रम बदलना है", "क्या मंथली रिपोर्ट डाउनलोड करते समय कॉलम चुनने का विकल्प उपलब्ध है?"),
        ("वर्कस्पेस शॉर्टकट की लिस्ट चाहिए", "एजेंट्स के लिए तेज़ी से काम करने हेतु कीबोर्ड शॉर्टकट की सूची कहाँ मिलेगी?"),
    ],
    ("hindi", "technical", "medium"): [
        ("बड़ी रिपोर्ट एक्सपोर्ट करने पर डाउनलोड रुक जाता है", "30 दिन से ज्यादा के टिकट एक्सपोर्ट करने पर फाइल 40% पर आकर फेल हो जाती है।"),
        ("वेबहुक इवेंट 20 मिनट देरी से आ रहे हैं", "कल दोपहर से {ep} के नोटिफिकेशन हमारे सर्वर पर काफी देरी से पहुँच रहे हैं।"),
        ("हाइफन वाले टिकट नंबर सर्च नहीं हो रहे", "पूरा टिकट नंबर डालने पर मिलता है, लेकिन आधा नंबर सर्च करने पर कभी-कभी खाली दिखता है।"),
        ("{ep} में रेट-लिमिट हेडर गायब हो गए हैं", "मंगलवार के अपडेट के बाद से API रिस्पॉन्स में X-RateLimit हेडर नहीं आ रहा।"),
        ("बड़ी PDF अटैचमेंट का प्रीव्यू नहीं दिखता", "2 MB से बड़ी PDF फाइल ब्राउज़र में खुलती नहीं, हालांकि डाउनलोड करने पर ठीक चलती है।"),
        ("एनालिटिक्स पेज खुलने में 15 सेकंड लग रहे हैं", "साप्ताहिक क्यू रिपोर्ट लोड होने में आजकल बहुत समय लग रहा है।"),
    ],
    ("hindi", "technical", "high"): [
        ("{ep} एंडपॉइंट पर बार-बार {code} एरर आ रहा है", "सुबह 11 बजे से हमारे लगभग आधे API रिक्वेस्ट {code} एरर से फेल हो रहे हैं। कृपया सर्वर जांचें।"),
        ("ग्राहकों के ईमेल से टिकट बनना बंद हो गया है", "सुबह से इनबाउंड ईमेल सिंक नहीं हो रहे हैं, बहुत सारे जरूरी ग्राहक जवाब अटक गए हैं।"),
        ("SSO लॉगिन करते ही 500 एरर आ रहा है", "आधे से ज्यादा एजेंट्स को लॉगिन रीडायरेक्ट के बाद 500 सर्वर एरर दिख रहा है।"),
        ("पोर्टल पर स्क्रीनशॉट अपलोड नहीं हो रहे", "ग्राहक टिकट सबमिट करते समय PNG या PDF जोड़ रहे हैं तो स्टोरेज एरर आ रहा है।"),
        ("लाइव अपडेट WebSocket बार-बार कट रहा है", "नए टिकट देखने के लिए एजेंट्स को हर मिनट पेज रिफ्रेश करना पड़ रहा है।"),
        ("CRM सिंक जॉब 3 घंटे से 0% पर अटका है", "सुबह 9 बजे से टिकट स्टेटस हमारे CRM में अपडेट नहीं हुआ है।"),
    ],
    ("hindi", "technical", "critical"): [
        ("पूरी API सेवा ठप: {ep} पर सिर्फ {code} आ रहा है", "हमारे सारे प्रोडक्शन रिक्वेस्ट {ep} पर {code} एरर दे रहे हैं। ग्राहक सपोर्ट पोर्टल पूरी तरह बंद है!"),
        ("लॉगिन करते ही पूरा डैशबोर्ड सफेद स्क्रीन हो जाता है", "{city} ऑफिस के सभी एजेंट्स को लॉगिन के बाद खाली सफेद स्क्रीन और JS एरर दिख रहा है।"),
        ("एक्सपोर्ट फाइल में दूसरे अकाउंट का डेटा दिख गया", "अभी डाउनलोड की गई फाइल में किसी अन्य ग्राहक के टिकट दिखे हैं। यह गंभीर समस्या है, तुरंत रोकें!"),
        ("ऑथ सर्वर {code} दे रहा है, कोई लॉगिन नहीं कर पा रहा", "हमारी पूरी 50 लोगों की टीम लॉगिन नहीं कर पा रही, {ep} टाइमआउट हो रहा है।"),
        ("ब्राउज़र टैब 5 मिनट में क्रैश हो रहा है", "आज के अपडेट के बाद टिकट टेबल 4 GB रैम खाकर क्रोम को क्रैश कर रही है।"),
        ("वेबहुक लूप से हमारा सर्वर डाउन हो गया", "आपका वेबहुक एक ही मैसेज सेकंड में 50 बार भेज रहा है जिससे हमारा API बैठ गया है।"),
    ],
    ("hindi", "security_incident", "low"): [
        ("SOC2 सुरक्षा रिपोर्ट की कॉपी चाहिए", "नमस्ते सुरक्षा टीम, हमारे वार्षिक वेंडर ऑडिट के लिए कृपया अपनी ताज़ा SOC2 रिपोर्ट साझा करें।"),
        ("ऑफिस IP पर लॉगिन सीमित कैसे करें", "हम चाहते हैं कि एजेंट्स केवल {city} ऑफिस VPN से लॉगिन कर पाएं। यह सेटिंग कहाँ है?"),
        ("डिलीट किए गए डेटा की रिटेंशन नीति बताएं", "टिकट डिलीट करने के कितने दिन बाद अटैचमेंट बैकअप से पूरी तरह हटते हैं?"),
        ("TLS वर्ज़न सपोर्ट की जानकारी", "कृपया पुष्टि करें कि क्या आपके सर्वर पर पुराना TLS 1.1 पूरी तरह बंद है।"),
        ("सुरक्षा सूचना के लिए PGP कुंजी", "जिम्मेदार सुरक्षा रिपोर्ट भेजने के लिए क्या आपकी कोई पब्लिक PGP कुंजी है?"),
        ("ऑडिट लॉग कितने दिन सुरक्षित रहते हैं", "{plan} प्लान में लॉगिन और परमिशन बदलाव के लॉग कितने दिनों तक देखे जा सकते हैं?"),
    ],
    ("hindi", "security_incident", "medium"): [
        ("स्पैम और फ़िशिंग टिकट फ़िल्टर पार कर रहे हैं", "डिस्पोज़ेबल ईमेल से 15 संदिग्ध लिंक वाले टिकट आए हैं। कृपया स्पैम सुरक्षा बढ़ाएं।"),
        ("पुराने कर्मचारी का टोकन अभी भी सक्रिय है", "एक घंटे पहले एजेंट को हटाने के बाद भी लॉग में उसका API टोकन चलता दिख रहा है।"),
        ("{city} से अनजान डिवाइस {dev} से लॉगिन अलर्ट", "हमारे एडमिन को {city} से {dev} पर लॉगिन का नोटिफिकेशन मिला है जो उनका नहीं है।"),
        ("कमज़ोर पासवर्ड सेट हो पा रहा है", "नए यूज़र बिना नंबर और स्पेशल कैरेक्टर के 6 अक्षर का पासवर्ड रख पा रहे हैं। इसे सख्त करें।"),
        ("स्टेजिंग लॉग में API कुंजी दिख गई थी", "हमने पुरानी कुंजी बदल दी है, कृपया पुष्टि करें कि पुराना टोकन तुरंत रद्द हो गया है।"),
        ("Cehpoint के नाम से फर्जी बिलिंग ईमेल", "एक ग्राहक को नकली कार्ड वेरिफिकेशन ईमेल आया है। जांच के लिए हेडर भेज रहे हैं।"),
    ],
    ("hindi", "security_incident", "high"): [
        ("एडमिन अकाउंट पर लगातार पासवर्ड हमले हो रहे हैं", "पिछले 5 मिनट में विदेशी IP से हमारे मुख्य एडमिन ईमेल पर 100 से ज्यादा गलत लॉगिन कोशिशें हुई हैं।"),
        ("वर्कस्पेस में अनजान API कुंजी बनाई गई", "रात 3 बजे किसी ने 'sync-bot-99' नाम की API कुंजी बनाई है। हमने डिलीट कर दी, लॉग जांचें।"),
        ("टिकट सब्जेक्ट में XSS स्क्रिप्ट चल गई", "एक ग्राहक के टिकट सब्जेक्ट में मौजूद स्क्रिप्ट से एजेंट के ब्राउज़र में पॉपअप खुल गया।"),
        ("{dev} से रात को 4,000 ईमेल एक्सपोर्ट हुए", "ऑडिट लॉग में काम के समय के बाहर {dev} से भारी डेटा डाउनलोड दिख रहा है।"),
        ("वेबहुक सीक्रेट लीक होने का संदेह है", "गलती से सीक्रेट की कोड में चली गई थी। तुरंत रोटेशन और डिलीवरी जांच चाहिए।"),
        ("पासवर्ड रीसेट की बाढ़ और नंबर बदलने की कोशिश", "हमारे मैनेजर के ईमेल पर लगातार रीसेट लिंक आ रहे हैं और फोन नंबर बदलने की कोशिश हुई है।"),
    ],
    ("hindi", "security_incident", "critical"): [
        ("तुरंत मदद: मेरा अकाउंट हैक हो गया है ({dev})", "किसी ने {dev} से लॉगिन करके 2FA बंद कर दिया और ग्राहकों का डेटा डाउनलोड कर रहा है। कृपया तुरंत अकाउंट लॉक करें!"),
        ("एडमिन क्यू में फिरौती का संदेश और डेटा डिलीट", "हैक किए गए टोकन से कोई क्यू डिलीट कर रहा है और धमकी भरा नोट डाला है। अभी पूरा सिस्टम सील करें!"),
        ("बिना लॉगिन के {ep} से ग्राहकों का डेटा दिख रहा है", "API में गंभीर बग है जिससे बिना ऑथेंटिकेशन दूसरे ग्राहकों के ईमेल दिख रहे हैं। तुरंत बंद करें!"),
        ("मुख्य एडमिन अकाउंट हाईजैक, रिकवरी ईमेल बदल गया", "15 मिनट पहले हमलावर ने एडमिन अकाउंट पर कब्ज़ा करके बाकी सभी एडमिन को हटा दिया है।"),
        ("अनजान OAuth ऐप सारे सुरक्षा टिकट पढ़ रहा है", "बिना अनुमति एक थर्ड-पार्टी ऐप जुड़ गया है। सभी सेशन और टोकन अभी रद्द करें।"),
        ("हज़ारों लॉगिन हमलों से दो अकाउंट कॉम्प्रोमाइज्ड", "लगातार क्रेडेंशियल स्टफिंग हमला चल रहा है और दो एजेंट्स के लॉगिन संदिग्ध दिख रहे हैं।"),
    ],
    ("hindi", "account", "low"): [
        ("वर्कस्पेस का नाम बदलना है", "कंपनी का नया नाम सेटिंग्स में कहाँ से अपडेट होगा, कृपया बताएं।"),
        ("एजेंट्स के लिए कस्टम ईमेल सिग्नेचर", "क्या हर एजेंट अपनी प्रोफाइल में हिंदी और अंग्रेजी दोनों में सिग्नेचर जोड़ सकता है?"),
        ("एक ही ग्राहक के दो प्रोफाइल जोड़ने हैं", "ग्राहक ने दो अलग ईमेल से टिकट भेजे हैं, क्या दोनों को मर्ज किया जा सकता है?"),
        ("समय क्षेत्र IST (Asia/Kolkata) करना है", "अभी सारे टिकट UTC समय में दिख रहे हैं, इसे भारतीय समय पर कैसे बदलें?"),
        ("कम प्राथमिकता वाले टिकट की आवाज़ बंद करना", "क्या सिर्फ क्रिटिकल टिकट के लिए साउंड अलर्ट ऑन रखने का विकल्प है?"),
        ("पुरानी क्यू को आर्काइव करने का तरीका", "हमारे पास एक पुरानी क्यू है जिसका उपयोग बंद हो गया है, उसे कैसे छिपाएं?"),
    ],
    ("hindi", "account", "medium"): [
        ("नए एजेंट का इनवाइट लिंक समय से पहले एक्सपायर", "कल भेजे गए इनवाइट लिंक पर क्लिक करने पर एक्सपायर्ड दिख रहा है जबकि 24 घंटे भी नहीं हुए।"),
        ("2FA SMS OTP 10 मिनट देरी से आ रहा है", "जब तक मोबाइल पर ओटीपी आता है, तब तक पोर्टल पर समय समाप्त हो जाता है।"),
        ("सुपरवाइज़र रोल की अनुमति काम नहीं कर रही", "सहकर्मी को बिलिंग सुपरवाइज़र बनाने के बाद भी उसे इनवॉइस पेज पर एरर दिख रहा है।"),
        ("प्रोफाइल का मुख्य ईमेल नहीं बदल रहा", "नया ईमेल डालने पर वेरिफिकेशन लिंक इनबॉक्स में आ ही नहीं रहा है।"),
        ("हटाए गए यूज़र का नाम लिस्ट में दिख रहा है", "पिछले हफ्ते एक एजेंट को हटाया था, पर असाइन ड्रॉपडाउन में अभी भी नाम आ रहा है।"),
        ("प्रोफाइल फोटो अपलोड करने पर एरर", "साधारण 200KB की JPEG फोटो अपलोड करने पर भी इनवैलिड फॉर्मेट दिखा रहा है।"),
    ],
    ("hindi", "account", "high"): [
        ("नया फोन लेने के बाद 2FA लॉक हो गया है", "पुराना फोन खराब हो गया और बैकअप कोड नहीं हैं। कृपया मेरी पहचान जांचकर 2FA रीसेट करें।"),
        ("वेरिफिकेशन के दौरान नया अकाउंट गलती से लॉक", "हमने आज ही {plan} अकाउंट बनाया और टीम जोड़ते ही अकाउंट सस्पेंड दिखाने लगा।"),
        ("हर 5 मिनट में सभी एजेंट लॉगआउट हो रहे हैं", "सेशन बार-बार टूट रहा है जिससे ग्राहकों को आधा लिखा जवाब खो जा रहा है।"),
        ("वर्कस्पेस ओनरशिप ट्रांसफर में 403 एरर", "हमारे पुराने एडमिन कल जा रहे हैं और ओनर बदलने पर परमिशन एरर आ रहा है।"),
        ("{city} में किसी भी नंबर पर OTP नहीं आ रहा", "सुबह से पूरी टीम को लॉगिन OTP मिलना बंद हो गया है, काम रुका हुआ है।"),
        ("गलती से एकमात्र एडमिन की परमिशन हट गई", "रोल बदलते समय आखिरी एडमिन भी एजेंट बन गया, अब सेटिंग्स कोई नहीं खोल पा रहा।"),
    ],
    ("hindi", "account", "critical"): [
        ("पूरी कंपनी वर्कस्पेस से बाहर लॉक हो गई है", "SSO चालू करते ही सभी 40 एजेंट और एडमिन बाहर हो गए हैं और इनवैलिड टेनेंट एरर आ रहा है!"),
        ("मुख्य ओनर अकाउंट डिसेबल होने से API बंद", "ओनर यूज़र अचानक डिसेबल दिख रहा है और उससे जुड़े सभी ऑटोमेशन रुक गए हैं।"),
        ("लाइव आउटेज के बीच ऑन-कॉल इंजीनियर का 2FA लॉक", "सिस्टम डाउन है और हमारे ऑन-कॉल सिक्योरिटी एडमिन लॉगिन नहीं कर पा रहे। तुरंत अनलॉक करें!"),
        ("लॉगिन करने पर खाली नया वर्कस्पेस दिख रहा है", "हमारा पूरा लाइव डेटा वाला वर्कस्पेस गायब दिख रहा है और खाली पेज खुल रहा है।"),
        ("सुबह की शिफ्ट के 45 एजेंट लॉगिन नहीं कर पा रहे", "सभी को 'Account not provisioned' दिख रहा है, कस्टमर कॉल लाइन जाम हो गई है।"),
        ("एक साथ 12 टीम अकाउंट ब्लॉक हो गए", "5 मिनट पहले अचानक पूरी टीम के अकाउंट फ्रॉड अलर्ट से लॉक हो गए। तुरंत चालू करें!"),
    ],
    ("hindi", "other", "low"): [
        ("सुझाव: कीबोर्ड से तेज़ ट्रायज मोड जोड़ें", "नया इंटरफेस बहुत साफ है। भविष्य में j/k की से टिकट बदलने का फीचर बहुत काम आएगा।"),
        ("{city} से पार्टनरशिप के बारे में पूछताछ", "हम {city} में बिज़नेस सॉफ्टवेयर लगाते हैं और आपके रीसेलर प्रोग्राम की जानकारी चाहते हैं।"),
        ("नए क्यू साइडबार डिज़ाइन की सराहना", "नया लेआउट बहुत तेज़ और साफ है, पूरी टीम की ओर से धन्यवाद।"),
        ("प्रोडक्ट रोडमैप वेबिनार का निमंत्रण", "आगामी बहुभाषी फीचर्स के डेमो कॉल में शामिल होने के लिए लिंक भेज सकते हैं क्या?"),
        ("फिनटेक कंपनियों की केस स्टडी चाहिए", "हमारी टीम भारतीय फिनटेक ग्राहकों के केस स्टडी देखना चाहती है।"),
        ("मासिक SLA रिपोर्ट टेम्पलेट के बारे में सवाल", "क्या आप SLA रिपोर्ट बनाने के लिए कोई रेडीमेड एक्सेल टेम्पलेट देते हैं?"),
    ],
    ("hindi", "other", "medium"): [
        ("पुराने हेल्पडेस्क से 15,000 टिकट इम्पोर्ट करने हैं", "अगले महीने हम पुराने सिस्टम से डेटा लाना चाहते हैं। कृपया सही JSON फॉर्मेट बताएं।"),
        ("हिंदी और बांग्ला नियम सेटअप पर मार्गदर्शन", "क्या एंटरप्राइज ऑनबोर्डिंग में क्षेत्रीय भाषाओं के ऑटो-राउटिंग नियम बनाना सिखाया जाता है?"),
        ("QA टेस्टिंग के लिए सैंडबॉक्स अकाउंट चाहिए", "हमारी डेव टीम वेबहुक टेस्ट करने के लिए एक अलग टेस्ट वर्कस्पेस चाहती है।"),
        ("15 नए एजेंट्स के लिए ट्रेनिंग सेशन", "{city} में हमारी नई टीम जुड़ी है, कृपया 45 मिनट का डेमो सेशन तय करें।"),
        ("कस्टम डोमेन CNAME वेरिफिकेशन अटका है", "6 घंटे पहले DNS रिकॉर्ड डाल दिया था, लेकिन पोर्टल पर अभी भी पेंडिंग दिखा रहा है।"),
        ("लीगल टीम के लिए DPA पर हस्ताक्षर", "साथ में हमारा डेटा प्रोसेसिंग एग्रीमेंट है, कृपया इस सप्ताह हस्ताक्षर करके भेजें।"),
    ],
    ("hindi", "other", "high"): [
        ("कॉन्ट्रैक्ट खत्म होने से पहले इम्पोर्ट फेल हो रहा है", "48 घंटे में पुराना हेल्पडेस्क बंद होगा और बल्क इम्पोर्ट आधे में अटक गया है। तुरंत मदद करें।"),
        ("कल सुबह RFP डेडलाइन के लिए कॉल चाहिए", "अंतिम वेंडर चयन से पहले ऑन-प्रिमाइस विकल्प की पुष्टि करनी है।"),
        ("कल 10 बजे तक डेटा रेजिडेंसी सर्टिफिकेट चाहिए", "हमारे ऑडिटर को भारत में डेटा स्टोरेज की लिखित पुष्टि कल सुबह तक चाहिए।"),
        ("कस्टम सपोर्ट डोमेन का SSL सर्टिफिकेट खत्म", "ग्राहकों को सपोर्ट पोर्टल खोलने पर ब्राउज़र में असुरक्षित वेबसाइट की चेतावनी दिख रही है।"),
        ("रिन्यूअल से पहले अकाउंट मैनेजर से संपर्क नहीं", "शुक्रवार से पहले {plan} अपग्रेड फाइनल करना है, कृपया तुरंत कॉल कराएं।"),
        ("कानूनी जांच के लिए आज शाम तक डेटा आर्काइव", "एक विशेष ग्राहक डोमेन के सभी पुराने टिकट आज शाम तक एक्सपोर्ट करने हैं।"),
    ],
    ("hindi", "other", "critical"): [
        ("पोर्टल SSL एरर से कोई ग्राहक टिकट नहीं भेज पा रहा", "हमारे कस्टम डोमेन पर प्राइवेसी एरर आ रहा है और पूरा पब्लिक सपोर्ट फॉर्म बंद पड़ा है!"),
        ("नियामक नोटिस पर 1 घंटे के भीतर जवाब चाहिए", "हमें एक रेगुलेटरी कंप्लायंस नोटिस मिला है, कृपया तुरंत लीगल व ट्रस्ट टीम से जोड़ें।"),
        ("30 मिनट में गो-लाइव है और डोमेन प्रोविजनिंग अटका है", "50,000 यूज़र्स के लिए 30 मिनट में पोर्टल लाइव करना है, तुरंत इंजीनियरिंग सहायता भेजें।"),
        ("पिछले 2 घंटे से लगातार SLA उल्लंघन पर एस्केलेशन", "शीर्ष प्रबंधन को तुरंत इंसिडेंट कॉल चाहिए कि बार-बार SLA क्यों टूट रहा है।"),
        ("इम्पोर्ट में लाइव क्यू के अंदर टेस्ट डेटा मिल गया", "प्रोडक्शन क्यू में गलती से 500 टेस्ट टिकट आ गए हैं, कृपया तुरंत रोलबैक करें!"),
        ("पोर्टल एरर की खबरें सोशल मीडिया पर चल रही हैं", "तुरंत आधिकारिक स्टेटस अपडेट दें ताकि हम ग्राहकों को जवाब दे सकें।"),
    ],

    # ---------------- BANGLA (BENGALI SCRIPT) ----------------
    ("bangla", "billing", "low"): [
        ("{inv} ইনভয়েসের জিএসটি কপি প্রয়োজন", "নমস্কার, আমাদের {plan} প্ল্যানের {inv} ইনভয়েসের জিএসটি পিডিএফ কপিটি পাঠালে উপকৃত হব। মাসিক হিসাবের জন্য লাগবে।"),
        ("বিলিং ইমেইল পরিবর্তনের নিয়ম জানতে চাই", "প্রতি মাসের ইনভয়েস আমাদের ফাইন্যান্স টিমের ইমেইলে পাঠানোর সেটিংস কোথায় পাব?"),
        ("বার্ষিক প্ল্যানে ছাড় সম্পর্কে প্রশ্ন", "আমরা মাসিক থেকে বার্ষিক {plan} প্ল্যানে যেতে চাই। ২০% ডিসকাউন্ট কি স্বয়ংক্রিয়ভাবে যুক্ত হবে?"),
        ("{inv} পেমেন্টের রসিদে SAC কোড থাকবে কি", "অডিটের জন্য আমাদের ইনভয়েসে SAC কোড থাকা দরকার, অনুগ্রহ করে জানাবেন।"),
        ("সিট কমালে প্রো-রেটেড ক্রেডিট কীভাবে পাব", "গত সপ্তাহে ২ জন এজেন্ট সরিয়েছি। বাকি দিনের টাকা কি পরের বিলে সমন্বয় হবে?"),
        ("ভেন্ডর রেজিস্ট্রেশনের জন্য ডকুমেন্ট চাই", "পরবর্তী রিনিউয়ালের আগে আমাদের অ্যাকাউন্টস টিমের আপনাদের প্যান ও জিএসটি সার্টিফিকেট প্রয়োজন।"),
    ],
    ("bangla", "billing", "medium"): [
        ("{inv} ইনভয়েসে কোম্পানির ঠিকানা ভুল এসেছে", "গত মাসে আমাদের অফিস পরিবর্তন হয়েছে, কিন্তু {inv} ইনভয়েসে পুরনো ঠিকানা দেখাচ্ছে। দয়া করে ঠিক করে দিন।"),
        ("{pay} পেমেন্টের রসিদ ডাউনলোড হচ্ছে না", "INR {amt} পেমেন্ট হয়ে গেছে, কিন্তু ডাউনলোড ক্লিক করলে ফাঁকা পেজ আসছে। কপিটি মেইল করুন।"),
        ("প্রোমো কোড কাজ করেনি, পুরো টাকা কেটেছে", "{plan} আপগ্রেডের সময় কোড দিয়েছিলাম, তবুও INR {amt} পুরো কেটে নিয়েছে। অনুগ্রহ করে দেখুন।"),
        ("নতুন কার্ড যোগ করতে এরর দেখাচ্ছে", "বিলিং সেটিংসে নতুন {pay} কার্ড সেভ করতে গেলে পেজ শুধু ঘুরছে।"),
        ("ইনভয়েসে অতিরিক্ত সিট চার্জ হয়েছে", "আমাদের ৭ জন ইউজার আছে, অথচ {inv} বিলে ৯ জন দেখানো হয়েছে। দয়া করে সংশোধন করুন।"),
        ("অটো-পে ম্যান্ডেট এখনও পেন্ডিং দেখাচ্ছে", "গতকাল {pay} দিয়ে ই-ম্যান্ডেট অনুমোদন করেছি, তাও ড্যাশবোর্ডে পেন্ডিং দেখাচ্ছে।"),
    ],
    ("bangla", "billing", "high"): [
        ("আমার অ্যাকাউন্ট থেকে INR {amt} দুইবার কেটেছে", "{plan} রিনিউ করার সময় {pay} থেকে পরপর দুইবার INR {amt} কেটে নিয়েছে। আজই অতিরিক্ত টাকা রিফান্ড করুন।"),
        ("{pay} পেমেন্ট সফল হলেও অ্যাকাউন্ট ফ্রি হয়ে গেছে", "সকালে {inv}-এর টাকা দিয়েছি এবং ব্যাংকের মেসেজ আছে, তবুও ওয়ার্কস্পেস ফ্রি প্ল্যানে নেমে গেছে।"),
        ("টাকা কেটেছে কিন্তু সাবস্ক্রিপশন চালু হয়নি", "{pay} থেকে INR {amt} কেটে নিয়েছে অথচ পেমেন্ট ফেইল্ড দেখাচ্ছে। দ্রুত ঠিক করুন।"),
        ("ব্যাংক ট্রান্সফারের পরও সাসপেনশন নোটিশ", "তিন দিন আগে NEFT করেছি, তাও আগামীকাল অ্যাকাউন্ট বন্ধের সতর্কবার্তা এসেছে।"),
        ("জরুরি ৫টি সিট কিনতে গেলে পেমেন্ট ফেইল", "বিকেলের ক্লায়েন্ট ডেমোর আগে নতুন সিট দরকার, কিন্তু সব কার্ড গেটওয়ে এরর দিচ্ছে।"),
        ("{inv} বিলে ভুল অতিরিক্ত ট্যাক্স যোগ হয়েছে", "আমাদের অফিস {city}-তে, তবুও জিএসটির সাথে বিদেশি ট্যাক্স ধরা হয়েছে। আজই ঠিক করুন।"),
    ],
    ("bangla", "billing", "critical"): [
        ("পেমেন্ট করার পরও পুরো ওয়ার্কস্পেস লক হয়ে গেছে", "গত সপ্তাহে {inv} (INR {amt}) শোধ করেছি, অথচ ১০ মিনিট আগে পুরো সাপোর্ট সিস্টেম বন্ধ করে দেওয়া হয়েছে!"),
        ("কর্পোরেট কার্ড থেকে অজানা INR {amt} চার্জ", "{pay} স্টেটমেন্টে Cehpoint-এর নামে অচেনা INR {amt} কাটা হয়েছে। এখনই বিলিং বন্ধ করে তদন্ত করুন!"),
        ("রিনিউয়াল চেকআউট ক্র্যাশ, ২ ঘণ্টায় মেয়াদ শেষ", "আমাদের চুক্তির মেয়াদ ২ ঘণ্টায় শেষ হচ্ছে এবং {pay} পেমেন্ট পেজ কাজ করছে না। লাইভ সেবা বন্ধ হয়ে যাবে!"),
        ("এক ঘণ্টায় চারবার INR {amt} কাটা হয়েছে", "সিস্টেমের ভুলে পরপর চারবার টাকা কেটেছে। এখনই অটো-চার্জ বন্ধ করে রিফান্ড করুন।"),
        ("বিলিং API {code} এরর দিচ্ছে", "লাইভ পেমেন্টের সময় {ep} প্রতিবার {code} এরর ফেরত দিচ্ছে।"),
        ("INR {amt} দেওয়ার সাথে সাথেই অ্যাকাউন্ট সাসপেন্ড", "{pay} দিয়ে টাকা দেওয়ার পর {plan} চালু না হয়ে পুরো কোম্পানির লগইন বন্ধ হয়ে গেছে।"),
    ],
    ("bangla", "technical", "low"): [
        ("ছোট স্ক্রিনে ফিল্টার ড্রপডাউন একটু ঢেকে যাচ্ছে", "ফায়ারফক্স ব্রাউজারে স্ট্যাটাস ড্রপডাউন এক্সপোর্ট বাটনের ওপর সামান্য চলে আসে। বড় সমস্যা নয়।"),
        ("{ep} পেজিনেশন সম্পর্কে তথ্য চাই", "{ep} কি কার্সার পেজিনেশন সাপোর্ট করে নাকি শুধু পেজ নম্বর? ডক্সে পরিষ্কার পেলাম না।"),
        ("অডিট লগ টেবিলের স্ক্রলবার নোট", "উইন্ডোজ ক্রোমে নিচের স্ক্রলবারটি মাঝে মাঝে সামান্য ঝিকমিক করে।"),
        ("ওয়েবহুক টাইমস্ট্যাম্প ফরম্যাট জানতে চাই", "ওয়েবহুকে created_at ফিল্ড কি সবসময় UTC ফরম্যাটে পাঠানো হয়?"),
        ("CSV এক্সপোর্টে কলাম সাজানো যাবে কি", "মাসিক রিপোর্ট ডাউনলোড করার সময় নিজের পছন্দমতো কলাম বেছে নেওয়া যায় কি?"),
        ("এজেন্টদের জন্য শর্টকাট তালিকা প্রয়োজন", "দ্রুত কাজের জন্য ওয়ার্কস্পেসের কীবোর্ড শর্টকাটের তালিকা কোথায় পাব?"),
    ],
    ("bangla", "technical", "medium"): [
        ("বড় রেঞ্জের CSV এক্সপোর্ট মাঝপথে আটকে যায়", "৩০ দিনের বেশি টিকিট ডাউনলোড করতে গেলে ৪৫% এ গিয়ে ফেইল হয়ে যায়।"),
        ("ওয়েবহুক মেসেজ ২০ মিনিট দেরিতে আসছে", "গতকাল বিকেল থেকে {ep}-এর ইভেন্টগুলো আমাদের সার্ভারে দেরিতে পৌঁছাচ্ছে।"),
        ("হাইফেন দেওয়া টিকিট নম্বর সার্চে আসছে না", "পুরো নম্বর লিখলে পাওয়া যায়, কিন্তু আংশিক সার্চে মাঝে মাঝে কোনো রেজাল্ট দেখায় না।"),
        ("{ep} রেসপন্সে রেট-লিমিট হেডার নেই", "মঙ্গলবারের আপডেটের পর থেকে API রেসপন্সে X-RateLimit হেডার আসছে না।"),
        ("বড় PDF ফাইল ইনলাইনে প্রিভিউ হচ্ছে না", "২ মেগাবাইটের বেশি PDF প্রিভিউতে ভাঙা আইকন দেখায়, যদিও ডাউনলোড করা যাচ্ছে।"),
        ("অ্যানালিটিক্স পেজ লোড হতে ১৫ সেকেন্ড লাগছে", "সাপ্তাহিক কিউ রিপোর্ট খুলতে আগের চেয়ে অনেক বেশি সময় নিচ্ছে।"),
    ],
    ("bangla", "technical", "high"): [
        ("{ep} এন্ডপয়েন্টে ঘন ঘন {code} এরর আসছে", "সকাল ১১টা থেকে আমাদের প্রায় ৪০% রিকোয়েস্ট {code} এরর দিয়ে ব্যর্থ হচ্ছে। সার্ভার লগ দেখুন।"),
        ("কাস্টমার ইমেইল থেকে নতুন টিকিট তৈরি হচ্ছে না", "সকাল থেকে ইনবাউন্ড ইমেইল সিঙ্ক বন্ধ হয়ে আছে, প্রচুর জরুরি টিকিট আটকে গেছে।"),
        ("SSO লগইন করার পর ৫০০ এরর দেখাচ্ছে", "অর্ধেকের বেশি এজেন্ট Okta লগইনের পর ৫০০ এরর পাচ্ছে।"),
        ("সাপোর্ট ফর্মে ছবি বা PDF আপলোড হচ্ছে না", "গ্রাহকরা স্ক্রিনশট আপলোড করতে গেলেই স্টোরেজ এরর দেখাচ্ছে।"),
        ("লাইভ টিকিট আপডেট WebSocket কাজ করছে না", "নতুন টিকিট দেখার জন্য এজেন্টদের প্রতি মিনিটে পেজ রিলোড করতে হচ্ছে।"),
        ("CRM সিঙ্ক জব ৩ ঘণ্টা ধরে ০% এ আটকে আছে", "সকাল ৯টা থেকে কোনো টিকিট স্ট্যাটাস আমাদের CRM-এ আপডেট হয়নি।"),
    ],
    ("bangla", "technical", "critical"): [
        ("সম্পূর্ণ আউটেজ: {ep} সব রিকোয়েস্টে {code} দিচ্ছে", "আমাদের সব প্রোডাকশন ট্রাফিক {code} এররে ফেইল হচ্ছে। কাস্টমার সাপোর্ট পুরোপুরি বন্ধ!"),
        ("লগইন করলেই ড্যাশবোর্ড সাদা স্ক্রিন হয়ে যাচ্ছে", "{city} অফিসের সব এজেন্ট লগইন করার সাথে সাথে ফাঁকা স্ক্রিন ও JS এরর দেখছে।"),
        ("এক্সপোর্ট ফাইলে অন্য কোম্পানির ডেটা চলে এসেছে", "ডাউনলোড করা ফাইলে অন্য গ্রাহকের মেসেজ দেখা গেছে। এখনই জরুরি পদক্ষেপ নিন!"),
        ("অথ সার্ভার {code} দিচ্ছে, কেউ ঢুকতে পারছে না", "আমাদের ৬০ জন এজেন্টের কেউ লগইন করতে পারছে না, {ep} টাইমআউট হচ্ছে।"),
        ("টিকিট টেবিল খুললেই ৫ মিনিটে ক্রোম ক্র্যাশ", "আজকের আপডেটের পর ব্রাউজার ৪ জিবি র‍্যাম নিয়ে বন্ধ হয়ে যাচ্ছে।"),
        ("ওয়েবহুক লুপে আমাদের সার্ভার ডাউন হয়ে গেছে", "আপনাদের সিস্টেম সেকেন্ডে ৫০ বার একই ওয়েবহুক পাঠিয়ে আমাদের API অচল করে দিচ্ছে।"),
    ],
    ("bangla", "security_incident", "low"): [
        ("SOC2 সিকিউরিটি রিপোর্টের কপি প্রয়োজন", "আমাদের বার্ষিক ভেন্ডর রিভিউয়ের জন্য এনডিএ-র অধীনে আপনাদের SOC2 রিপোর্ট পাঠাবেন কি?"),
        ("অফিস আইপি থেকে লগইন সীমাবদ্ধ করার নিয়ম", "আমরা শুধু {city} অফিস ভিপিএন আইপি থেকে এজেন্ট লগইন চালু করতে চাই। কোথায় সেট করব?"),
        ("ডিলিট করা ডেটা ব্যাকআপে কতদিন থাকে", "টিকিট মুছে ফেলার পর এনক্রিপ্টেড ব্যাকআপ থেকে ফাইল কতদিনে মুছে যায়?"),
        ("TLS সাইফার সাপোর্ট সম্পর্কে প্রশ্ন", "আপনাদের API এন্ডপয়েন্টে পুরনো TLS 1.1 সম্পূর্ণ বন্ধ আছে কিনা নিশ্চিত করবেন।"),
        ("সিকিউরিটি রিপোর্টের জন্য PGP কী", "নিরাপত্তা সংক্রান্ত তথ্য পাঠানোর জন্য আপনাদের কোনো পাবলিক PGP কী আছে কি?"),
        ("অডিট লগ কতদিন সংরক্ষিত থাকে", "{plan} প্ল্যানে লগইন ও পারমিশন পরিবর্তনের লগ কতদিনের জন্য দেখা যায়?"),
    ],
    ("bangla", "security_incident", "medium"): [
        ("স্প্যাম ফিল্টার এড়িয়ে ফিশিং টিকিট আসছে", "অচেনা ডোমেইন থেকে সন্দেহজনক লিঙ্কসহ ১৫টি টিকিট এসেছে। অনুগ্রহ করে ফিল্টার কড়া করুন।"),
        ("প্রাক্তন কর্মীর API টোকেন এখনও সচল", "এক ঘণ্টা আগে অ্যাকাউন্ট বন্ধ করার পরও অডিট লগে পুরনো টোকেন চলতে দেখা যাচ্ছে।"),
        ("{city} থেকে অচেনা ডিভাইস {dev} লগইন অ্যালার্ট", "আমাদের এক অ্যাডমিন {city} থেকে {dev}-এ অচেনা লগইনের মেইল পেয়েছেন।"),
        ("দুর্বল পাসওয়ার্ড সেট করা যাচ্ছে", "নতুন ইউজাররা মাত্র ৬ অক্ষরের সহজ পাসওয়ার্ড দিতে পারছে। কঠোর নিয়ম চালু করা দরকার।"),
        ("স্টেজিং লগে API কী প্রকাশ পেয়েছিল", "আমরা পুরনো কী বদলে ফেলেছি, অনুগ্রহ করে নিশ্চিত করুন আগের টোকেন বাতিল হয়েছে।"),
        ("Cehpoint-এর নামে ভুয়া বিলিং ইমেইল", "একজন গ্রাহক কার্ড ভেরিফিকেশনের ভুয়া মেইল পেয়েছেন। হেডার সংযুক্ত করলাম।"),
    ],
    ("bangla", "security_incident", "high"): [
        ("অ্যাডমিন অ্যাকাউন্টে ব্রুট-ফোর্স আক্রমণ চলছে", "গত ৫ মিনিটে বিদেশি আইপি থেকে আমাদের মূল অ্যাডমিন ইমেইলে ১২০ বার ভুল লগইন চেষ্টা হয়েছে।"),
        ("অজানা API কী 'sync-bot-99' তৈরি হয়েছে", "রাত ৩টায় আমাদের সেটিংসে অচেনা একটি API কী দেখা গেছে। আমরা মুছে দিয়েছি, লগ দেখুন।"),
        ("টিকিট সাবজেক্টে XSS স্ক্রিপ্ট চলেছে", "একটি টিকিটের সাবজেক্টে স্ক্রিপ্ট ট্যাগ থাকায় এজেন্টের ব্রাউজারে অ্যালার্ট পপআপ উঠেছে।"),
        ("{dev} থেকে রাতে ৪,০০০ ইমেইল এক্সপোর্ট হয়েছে", "অফিস সময়ের বাইরে {dev} থেকে বিপুল গ্রাহক ডেটা ডাউনলোডের লগ দেখা যাচ্ছে।"),
        ("ওয়েবহুক সিক্রেট ফাঁস হওয়ার আশঙ্কা", "আমাদের ওয়েবহুক সিক্রেট ভুলবশত কোডে চলে গিয়েছিল। জরুরি রোটেশন প্রয়োজন।"),
        ("পাসওয়ার্ড রিসেটের বন্যা ও ফোন নম্বর বদলের চেষ্টা", "আমাদের ডিরেক্টরের অ্যাকাউন্টে অসংখ্য রিসেট মেইল আসছে এবং নম্বর বদলানোর চেষ্টা হয়েছে।"),
    ],
    ("bangla", "security_incident", "critical"): [
        ("জরুরি: আমার অ্যাকাউন্টে অচেনা ডিভাইস ({dev}) থেকে লগইন হয়েছে", "হ্যাকার 2FA বন্ধ করে কাস্টমার ডেটা ডাউনলোড করছে! অনুগ্রহ করে এখনই পুরো ওয়ার্কস্পেস লক করুন!"),
        ("অ্যাডমিন কিউতে মুক্তিপণের মেসেজ ও ডেটা ডিলিট", "কম্প্রোমাইজড টোকেন দিয়ে কেউ কিউ মুছে দিচ্ছে। মুহূর্তের মধ্যে সব সেশন বন্ধ করুন!"),
        ("লগইন ছাড়াই {ep} থেকে গ্রাহকদের ডেটা দেখা যাচ্ছে", "API-তে মারাত্মক ত্রুটি দেখা দিয়েছে, অথেনটিকেশন ছাড়াই অন্যের ইমেইল আসছে। P0 ইনসিডেন্ট!"),
        ("মূল অ্যাডমিন অ্যাকাউন্ট হাইজ্যাক, ইমেইল বদলে গেছে", "১৫ মিনিট আগে কেউ ওনার অ্যাকাউন্ট দখল করে বাকি সব অ্যাডমিনকে রিমুভ করে দিয়েছে।"),
        ("অজানা OAuth অ্যাপ সব সিকিউরিটি টিকিট পড়ছে", "অনুমতি ছাড়া একটি অ্যাপ যুক্ত হয়েছে। এখনই সব টোকেন বাতিল করুন।"),
        ("হাজার হাজার লগইন হামলায় ২টি অ্যাকাউন্ট হ্যাকড", "লাইভ ক্রেডেনশিয়াল স্টাফিং চলছে এবং দুজন এজেন্টের অ্যাকাউন্ট ঝুঁকিতে আছে।"),
    ],
    ("bangla", "account", "low"): [
        ("ওয়ার্কস্পেসের নাম কীভাবে পরিবর্তন করব", "আমাদের ব্র্যান্ডের নাম একটু বদলেছে, সেটিংস থেকে ডিসপ্লে নাম কোথায় বদলাব?"),
        ("এজেন্টদের জন্য দ্বিভাষিক সিগনেচার", "প্রতিটি এজেন্টের প্রোফাইলে বাংলা ও ইংরেজি ইমেইল সিগনেচার যোগ করার উপায় আছে কি?"),
        ("একই গ্রাহকের দুটি প্রোফাইল এক করতে চাই", "গ্রাহক দুটি ভিন্ন ইমেইল থেকে লিখেছেন, তাঁর পুরনো টিকিটগুলো একসাথে করা যাবে কি?"),
        ("টাইমজোন IST (Asia/Kolkata) সেট করতে চাই", "সব সময় এখন UTC দেখাচ্ছে, ভারতীয় সময় চালু করার অপশন কোথায়?"),
        ("লো-প্রায়োরিটি টিকিটের সাউন্ড বন্ধ করা", "শুধু ক্রিটিক্যাল টিকিটের জন্য অ্যালার্ট সাউন্ড রাখার সুবিধা আছে কি?"),
        ("পুরনো ব্যবহারহীন কিউ আর্কাইভ করার নিয়ম", "একটি পুরনো কিউ আর ব্যবহার হয় না, সেটি মুছে না ফেলে কীভাবে আর্কাইভ করব?"),
    ],
    ("bangla", "account", "medium"): [
        ("নতুন এজেন্টের ইনভাইট লিঙ্ক আগেই মেয়াদোত্তীর্ণ", "গতকাল পাঠানো লিঙ্ক ২৪ ঘণ্টা না পেরোতেই এক্সপায়ার্ড দেখাচ্ছে।"),
        ("2FA SMS OTP আসতে ১০ মিনিট দেরি হচ্ছে", "মোবাইলে কোড আসার আগেই ব্রাউজারে সেশন টাইমআউট হয়ে যাচ্ছে।"),
        ("সুপারভাইজার রোলের পারমিশন কাজ করছে না", "বিলিং সুপারভাইজার রোল দেওয়ার পরও সহকর্মী ইনভয়েস দেখতে পারছেন না।"),
        ("প্রোফাইলের মূল ইমেইল আপডেট হচ্ছে না", "নতুন ইমেইল দেওয়ার পর কনফার্মেশন মেইল ইনবক্সে আসছে না।"),
        ("রিমুভ করা এজেন্ট এখনও ড্রপডাউনে দেখাচ্ছে", "গত সপ্তাহে যাকে বাদ দিয়েছি, অ্যাসাইন তালিকায় তাঁর নাম রয়ে গেছে।"),
        ("প্রোফাইল ছবি আপলোড করলে এরর দেখায়", "২০০ কেবি JPEG ছবি দিলেও ইনভ্যালিড ফরম্যাট এরর দিচ্ছে।"),
    ],
    ("bangla", "account", "high"): [
        ("নতুন ফোন নেওয়ায় 2FA কোড হারিয়ে গেছে", "পুরনো ফোন নষ্ট হয়ে যাওয়ায় অথেনটিকেটর কোড নেই। জরুরিভাবে 2FA রিসেট প্রয়োজন।"),
        ("ভেরিফিকেশনের সময় নতুন অ্যাকাউন্ট লক", "আজ {plan} অ্যাকাউন্ট খুলে টিম যোগ করার সাথে সাথেই সাসপেন্ড দেখাচ্ছে।"),
        ("প্রতি ৫ মিনিটে সব এজেন্ট লগআউট হয়ে যাচ্ছে", "সেশন টিকছে না, ফলে গ্রাহকদের উত্তর লেখার মাঝপথেই মুছে যাচ্ছে।"),
        ("ওনারশিপ ট্রান্সফার করতে গেলে ৪০৩ এরর", "আমাদের বর্তমান ওনার কাল ছুটিতে যাচ্ছেন, কিন্তু ট্রান্সফার বাটন কাজ করছে না।"),
        ("{city}-তে কারও ফোনেই OTP আসছে না", "সকাল থেকে টিমের কেউ লগইন কোড পাচ্ছে না, সমস্ত কাজ বন্ধ হয়ে আছে।"),
        ("ভুলবশত একমাত্র অ্যাডমিনের পারমিশন চলে গেছে", "রোল আপডেটের সময় অ্যাডমিন সাধারণ এজেন্ট হয়ে যাওয়ায় কেউ সেটিংস খুলতে পারছে না।"),
    ],
    ("bangla", "account", "critical"): [
        ("SSO চালুর পর পুরো টিম লকআউট হয়ে গেছে", "সকল ৪০ জন এজেন্ট ও অ্যাডমিন ঢুকতে পারছেন না, ইনভ্যালিড টেন্যান্ট এরর আসছে!"),
        ("ওনার অ্যাকাউন্ট হঠাৎ ডিসএবল হয়ে গেছে", "মূল ওনার অ্যাকাউন্ট বন্ধ দেখানোয় সব ইন্টিগ্রেশন মুহূর্তে থেমে গেছে।"),
        ("লাইভ আউটেজের মধ্যে অন-কল ইঞ্জিনিয়ারের 2FA ব্লক", "সিস্টেম ডাউন কিন্তু আমাদের সিকিউরিটি লিড লগইন করতে পারছেন না। দ্রুত অ্যাক্সেস দিন!"),
        ("লগইন করলে ফাঁকা নতুন ওয়ার্কস্পেস খুলছে", "আমাদের আসল প্রোডাকশন ডেটা না দেখিয়ে একেবারে খালি পেজ দেখাচ্ছে।"),
        ("সকালের শিফটের ৪৫ জন এজেন্ট ঢুকতে পারছেন না", "সবার স্ক্রিনে 'Account not provisioned' দেখাচ্ছে, কাস্টমার কিউ জমে যাচ্ছে।"),
        ("ভুল ফ্রড ফ্ল্যাগে ১২টি অ্যাকাউন্ট একসাথে ব্লক", "৫ মিনিট আগে পুরো টিমের লগইন বন্ধ হয়ে গেছে। এখনই সচল করুন!"),
    ],
    ("bangla", "other", "low"): [
        ("পরামর্শ: কীবোর্ড ট্রায়াজ মোড যোগ করলে ভালো হয়", "নতুন ইন্টারফেস খুব পরিষ্কার। দ্রুত টিকিট দেখার জন্য j/k শর্টকাট থাকলে আরও ভালো হবে।"),
        ("{city} থেকে রিসেলার পার্টনারশিপের খোঁজ", "আমরা {city}-তে ক্লায়েন্টদের জন্য সফটওয়্যার সেটআপ করি, আপনাদের পার্টনার প্রোগ্রাম সম্পর্কে জানতে চাই।"),
        ("নতুন কিউ সাইডবার ডিজাইন খুব ভালো হয়েছে", "কিউ তালিকা এখন অনেক সহজে পড়া যাচ্ছে, প্রোডাক্ট টিমকে ধন্যবাদ।"),
        ("রোডম্যাপ ওয়েবিনারে যোগ দেওয়ার অনুরোধ", "আগামী মাল্টিলিঙ্গুয়াল ফিচারের ডেমো কলে আমাদের আমন্ত্রণ জানালে খুশি হব।"),
        ("ফিনটেক গ্রাহকদের কেস স্টাডি প্রয়োজন", "ভারতীয় ফিনটেক কোম্পানির ব্যবহারের উদাহরণ থাকলে শেয়ার করবেন কি?"),
        ("মাসিক SLA রিপোর্ট টেমপ্লেট আছে কি", "নেতৃত্বকে দেখানোর জন্য কোনো রেডিমেড এক্সেল রিপোর্ট টেমপ্লেট দেন কি?"),
    ],
    ("bangla", "other", "medium"): [
        ("পুরনো সিস্টেম থেকে ১৫,০০০ টিকিট ইমপোর্ট করব", "আগামী মাসে ডেটা মাইগ্রেশন করতে চাই। অনুমোদিত JSON ফরম্যাট পাঠালে উপকার হয়।"),
        ("বাংলা ও হিন্দি রাউটিং নিয়ম শেখার সেশন", "এন্টারপ্রাইজ অনবোর্ডিংয়ে কি আঞ্চলিক ভাষার নিয়ম সেটআপ দেখানো হয়?"),
        ("QA পরীক্ষার জন্য স্যান্ডবক্স ওয়ার্কস্পেস চাই", "ওয়েবহুক পরিবর্তনের পরীক্ষার জন্য একটি নন-প্রোডাকশন এনভায়রনমেন্ট প্রয়োজন।"),
        ("১৫ জন নতুন এজেন্টের জন্য ট্রেনিং সেশন", "{city}-তে আমাদের নতুন ব্যাচ জয়েন করেছে, ৪৫ মিনিটের একটি অনবোর্ডিং কল চাই।"),
        ("কাস্টম ডোমেইন CNAME ভেরিফিকেশন আটকে আছে", "৬ ঘণ্টা আগে DNS রেকর্ড দিয়েছি, এখনও পেন্ডিং দেখাচ্ছে।"),
        ("লিগ্যাল টিমের জন্য DPA স্বাক্ষর প্রয়োজন", "সংযুক্ত ডেটা প্রসেসিং অ্যাগ্রিমেন্টে এই সপ্তাহে স্বাক্ষর করে পাঠালে ভালো হয়।"),
    ],
    ("bangla", "other", "high"): [
        ("পুরনো হেল্পডেস্ক বন্ধের আগে ইমপোর্ট ফেইল হচ্ছে", "৪৮ ঘণ্টায় চুক্তি শেষ হচ্ছে এবং বাল্ক ইমপোর্ট অর্ধেক গিয়ে থেমে গেছে। দ্রুত সাহায্য করুন।"),
        ("আগামীকাল সকালের RFP ডেডলাইনের জন্য কল", "অন-প্রেমিস ডিপ্লয়মেন্ট অপশন নিয়ে জরুরি কনফার্মেশন দরকার।"),
        ("কাল সকাল ১০টার মধ্যে ডেটা রেসিডেন্সি সার্টিফিকেট", "আমাদের অডিটর ভারতে ডেটা সংরক্ষণের লিখিত প্রমাণ কাল সকালেই চেয়েছেন।"),
        ("কাস্টম সাপোর্ট ডোমেইনের SSL মেয়াদ শেষ", "গ্রাহকরা পোর্টালে ঢুকতে গেলে ব্রাউজারে সিকিউরিটি ওয়ার্নিং দেখাচ্ছে।"),
        ("রিনিউয়ালের আগে অ্যাকাউন্ট ম্যানেজারকে পাচ্ছি না", "শুক্রবারের আগে {plan} আপগ্রেড চূড়ান্ত করতে হবে, অনুগ্রহ করে দ্রুত কল করান।"),
        ("লিগ্যাল হোল্ডের জন্য আজই ডেটা আর্কাইভ দরকার", "একটি নির্দিষ্ট ক্লায়েন্ট ডোমেইনের সমস্ত টিকিট আজকের মধ্যেই এক্সপোর্ট করতে হবে।"),
    ],
    ("bangla", "other", "critical"): [
        ("পোর্টাল SSL এররে কোনো গ্রাহক টিকিট দিতে পারছেন না", "আমাদের কাস্টম ডোমেইনে প্রাইভেসি এরর আসায় পুরো সাপোর্ট পোর্টাল অচল হয়ে আছে!"),
        ("রেগুলেটরি নোটিশের জন্য ১ ঘণ্টার মধ্যে সাড়া চাই", "একটি কমপ্লায়েন্স নোটিশ এসেছে, এখনই আপনাদের লিগ্যাল ও ট্রাস্ট টিমের সাথে যোগাযোগ করিয়ে দিন।"),
        ("৩০ মিনিটে গো-লাইভ, ডোমেইন প্রোভিশনিং আটকে আছে", "৫০,০০০ ইউজারের জন্য লাইভ করব কিন্তু ডোমেইন রাউটিং এখনও চালু হয়নি।"),
        ("গত ২ ঘণ্টার SLA ব্রেচ নিয়ে জরুরি এস্ক্যালেশন", "ম্যানেজমেন্ট অবিলম্বে ইনসিডেন্ট কল চেয়েছে।"),
        ("মাইগ্রেশনে লাইভ কিউতে টেস্ট টিকিট ঢুকে গেছে", "প্রোডাকশন কিউতে ৫০০ টেস্ট ডেটা চলে এসেছে, এখনই রোলব্যাক করা দরকার!"),
        ("পোর্টাল ডাউন নিয়ে গ্রাহকরা সোশ্যাল মিডিয়ায় লিখছেন", "এখনই অফিশিয়াল স্ট্যাটাস আপডেট দিন যাতে আমরা উত্তর দিতে পারি।"),
    ],

    # ---------------- HINGLISH (ROMANISED HINDI) ----------------
    ("hinglish", "billing", "low"): [
        ("Bhai {inv} ka GST invoice bhej dena", "Hi team, hamare {plan} plan ke {inv} ka GST PDF chahiye tha month-end accounting ke liye. Free hoke bhej dena."),
        ("Billing email change karne ka option kahan hai", "Sir please batayiye ki har mahine ka bill mere accountant ke email pe kaise jaye?"),
        ("Annual {plan} plan pe discount milega kya", "Hum monthly se yearly shift hone ka soch rahe hain, kya 20% off automatically apply hoga?"),
        ("{inv} receipt mein SAC code hota hai kya", "Audit wale puch rahe the ki Cehpoint ke invoice mein HSN/SAC code mentioned rehta hai ya nahi."),
        ("2 seats remove ki hain, credit kab milega", "Last week 2 agents delete kiye the, unka bacha hua paisa next bill mein adjust hoga kya?"),
        ("Vendor onboarding ke liye GST certificate chahiye", "Next quarter renewal se pehle finance team ko aapke bank details aur PAN/GST chahiye."),
    ],
    ("hinglish", "billing", "medium"): [
        ("{inv} bill pe purana office address aa raha hai", "Hello, hamara address change ho gaya tha par {inv} mein abhi bhi purana address print hua hai, update kar dijiye."),
        ("{pay} payment ka PDF download nahi ho raha", "INR {amt} pay ho gaya hai par invoice download pe click karne se blank page khul raha hai."),
        ("Coupon code lagaya tha fir bhi full INR {amt} kata", "{plan} upgrade karte time code dala tha, par discount apply nahi hua. Please check karo."),
        ("Naya {pay} card add nahi ho raha settings mein", "Purana card expire ho raha hai, naya card save kar raha hoon toh page bas ghoom raha hai."),
        ("Bill mein 2 extra seats ka charge lag gaya", "Hamare team mein sirf 6 log hain par {inv} mein 8 seats ka INR {amt} laga diya hai."),
        ("Auto-pay mandate abhi tak pending dikha raha", "Kal hi {pay} app se mandate approve kiya tha, dashboard pe abhi bhi pending aa raha hai."),
    ],
    ("hinglish", "billing", "high"): [
        ("Sir {pay} se INR {amt} do baar kat gaya hai", "Abhi {plan} renew karte waqt 2 minute mein do baar INR {amt} debit ho gaya. Please ek refund aaj hi process karo."),
        ("Payment ho gaya par account Free plan pe aa gaya", "Subah {pay} se {inv} pay kiya, bank se message bhi aaya, fir bhi workspace downgrade ho gaya."),
        ("Paise kat gaye par plan active nahi hua", "Bhai {pay} se INR {amt} kat chuke hain aur screen pe failed dikha diya. Jaldi active kar do."),
        ("NEFT karne ke baad bhi suspension email aaya", "3 din pehle {inv} ka transfer kar diya tha, fir bhi kal account band hone ka warning aaya hai."),
        ("Urgent 5 seats add karni hain, payment fail ho raha", "Shaam ko client demo hai aur har card pe gateway error aa raha hai, please help."),
        ("{inv} pe galat extra tax lag gaya hai", "Hum {city} se hain fir bhi GST ke upar foreign tax jod diya hai. Aaj hi sahi invoice bhejo."),
    ],
    ("hinglish", "billing", "critical"): [
        ("Payment ke baad bhi poora workspace lock kar diya!", "Last week {inv} (INR {amt}) pay kiya tha aur 10 min pehle poora account suspend ho gaya. Sab agents ruk gaye hain!"),
        ("Corporate card se bina permission INR {amt} kat gaye", "Hamare {pay} statement mein Cehpoint se unknown INR {amt} charge dikh raha hai. Turant billing roko!"),
        ("2 ghante mein contract expire aur checkout crash ho raha", "Renewal ke liye {pay} portal khol rahe hain toh error aa raha hai, live support band ho jayega!"),
        ("1 ghante mein 4 baar INR {amt} kat chuka hai", "Aapke system glitch se lagatar 4 baar paise kat gaye. Turant auto-debit band karo bhai!"),
        ("Billing API {ep} pe {code} error aa raha hai", "Live settlement window mein har call {code} de rahi hai, bahut bada nuksan ho raha hai."),
        ("INR {amt} pay karte hi poori company block ho gayi", "{pay} se pay kiya aur {plan} chalu hone ki jagah login hi suspend kar diya."),
    ],
    ("hinglish", "technical", "low"): [
        ("Chota sa UI issue hai ticket filter mein", "Choti screen pe status dropdown export button ke upar thoda overlap hota hai, bas bata raha tha."),
        ("{ep} pagination docs mein mil nahi raha", "Bhai {ep} mein cursor pagination chalta hai kya ya sirf page/limit hai?"),
        ("Audit log table ka scrollbar thoda flicker karta hai", "Windows Chrome pe horizontal scrollbar halkasa hilta hai, baaki sab sahi hai."),
        ("Webhook created_at UTC hota hai kya", "Confirm kar do ki webhook payload ka timestamp hamesha UTC mein aata hai na?"),
        ("CSV export mein columns choose kar sakte hain kya", "Monthly report download karte waqt columns reorder karne ka option hai kya?"),
        ("Workspace keyboard shortcuts ki list milegi kya", "Agents ke fast kaam ke liye shortcuts ki cheat sheet ho toh share kar do."),
    ],
    ("hinglish", "technical", "medium"): [
        ("Bada CSV export 45% pe ruk jata hai", "30 din se zyada ka data download karne jao toh export beech mein fail ho jata hai."),
        ("Webhooks 20 minute late aa rahe hain", "Kal dopahar se {ep} ke events hamare server pe 20 min delay se pahunch rahe hain."),
        ("Hyphen wale ticket ID partial search mein nahi aate", "Poora ticket number daalne par milta hai par aadha daalne pe blank aata hai."),
        ("{ep} response se rate-limit headers gayab hain", "Tuesday ke update ke baad X-RateLimit-Remaining header nahi aa raha."),
        ("2 MB se badi PDF preview nahi ho rahi", "Customer ki PDF inline khulti nahi hai, bas download karke dekhna padta hai."),
        ("Analytics page khulne mein 15 second lag rahe", "Pehle 2 second mein khulta tha, ab weekly queue stats bahut slow load ho rahe hain."),
    ],
    ("hinglish", "technical", "high"): [
        ("{ep} endpoint pe subah se {code} error aa raha hai", "11 AM se hamare 40% API calls {code} error se fail ho rahe hain. Please jaldi check karo."),
        ("Customer emails se naye tickets banne band ho gaye", "Subah se inbound email sync ruka hua hai, bahut saare urgent tickets pending pade hain."),
        ("SSO login ke baad 500 error aa raha hai", "Aadhe se zyada agents ko Okta redirect ke baad 500 Internal Error dikh raha hai."),
        ("Portal pe screenshot upload nahi ho raha", "Customers form pe PNG/PDF attach kar rahe hain toh storage error aa raha hai."),
        ("Live updates WebSocket disconnect ho raha hai", "Agents ko har minute page refresh karna pad raha hai naye tickets dekhne ke liye."),
        ("CRM sync 3 ghante se 0% pe atka hua hai", "Subah 9 baje se koi bhi ticket status CRM mein sync nahi hua."),
    ],
    ("hinglish", "technical", "critical"): [
        ("Poora system down: {ep} pe sirf {code} aa raha hai", "100% production requests {ep} pe {code} de rahi hain. Hamara poora portal band pada hai!"),
        ("Login karte hi white screen crash aa raha hai", "{city} office ke sabhi agents login karte hi blank screen aur JS error dekh rahe hain."),
        ("Export file mein kisi aur company ka data aa gaya!", "Abhi ticket export kiya toh usmein doosre client ke messages dikh rahe hain. P0 bug hai turant roko!"),
        ("Auth service {code} de rahi hai, koi login nahi kar pa raha", "60 agents mein se ek bhi sign in nahi kar pa raha, {ep} timeout ho raha hai."),
        ("Ticket table 5 min mein Chrome crash kar rahi hai", "Aaj ke update ke baad browser tab 4 GB RAM kha ke hang aur crash ho raha hai."),
        ("Webhook loop ne hamara server gira diya", "Aapka server ek hi webhook second mein 50 baar bhej raha hai aur hamari API down ho gayi!"),
    ],
    ("hinglish", "security_incident", "low"): [
        ("Annual audit ke liye SOC2 report chahiye thi", "Hi security team, vendor review ke liye latest SOC2 Type II summary mil sakti hai kya?"),
        ("Office VPN IP pe login restrict kaise karein", "Hum chahte hain agents sirf {city} office VPN IP se login kar sakein, setting kahan hai?"),
        ("Deleted tickets backup mein kitne din rehte hain", "Data delete karne ke baad encrypted backup se attachments kab purge hote hain?"),
        ("TLS 1.1 disable hai ya nahi confirm karo", "Hamare scanner ne pucha hai ki aapke endpoints pe sirf TLS 1.2+ enabled hai na?"),
        ("Security bugs report karne ke liye PGP key hai kya", "Responsible disclosure email bhejne ke liye aapki public PGP key chahiye."),
        ("{plan} plan mein audit logs kitne din save rehte hain", "Login aur role change ke logs kitne mahine tak export kiye ja sakte hain?"),
    ],
    ("hinglish", "security_incident", "medium"): [
        ("Spam aur phishing tickets filter bypass kar rahe hain", "Disposable emails se 15 ajeeb link wale tickets aaye hain. Please spam filter tight karo."),
        ("Purane employee ka API token abhi bhi chal raha", "1 ghante pehle agent deactivate kiya tha par logs mein abhi bhi polling dikh rahi hai."),
        ("{city} se unknown device {dev} login alert aaya", "Hamare ek admin ko {city} se {dev} pe login notification aaya hai jo unka nahi hai."),
        ("Weak password allow ho raha hai portal pe", "Naye users sirf 6 letters ka simple password rakh pa rahe hain, strict rule lagao."),
        ("Staging log mein ek purani API key dikh gayi", "Humne key rotate kar di hai, bas confirm kar do ki purana token turant block ho gaya."),
        ("Cehpoint ke naam se fake billing email aaya client ko", "Ek client ko card verify karne wala fake email mila hai, headers attach kar raha hoon."),
    ],
    ("hinglish", "security_incident", "high"): [
        ("Admin account pe lagatar brute-force attack ho raha", "5 minute mein bahar ke IPs se 120 failed login attempts aa chuke hain main admin email pe."),
        ("Raat 3 baje unknown API key 'sync-bot-99' bani hai", "Settings mein ek ajeeb API key dikhi jo kisi ne nahi banayi. Delete kar di hai, logs check karo."),
        ("Ticket subject mein XSS script chal gayi", "Ek ticket ke subject mein script tag tha jisse agent ke browser mein alert khul gaya."),
        ("{dev} se raat ko 4,000 emails export hue hain", "Audit log mein working hours ke bahar {dev} se bulk data download dikh raha hai."),
        ("Webhook secret leak hone ka doubt hai", "Shayad secret key repo mein commit ho gayi hai. Turant rotate karna hai aur logs dekhne hain."),
        ("CEO ke account pe password reset flood aa raha hai", "Lagatar reset emails aa rahe hain aur kisi ne recovery phone number change karne ki koshish ki."),
    ],
    ("hinglish", "security_incident", "critical"): [
        ("Bhai mera account hack ho gaya hai jaldi dekho!", "Kisi ne {dev} se login karke 2FA band kar diya aur customer data export kar raha hai. Turant lock karo!"),
        ("Admin queue mein extortion note aur queues delete ho rahi", "Compromised token se koi saari queues delete kar raha hai. Abhi ke abhi poora workspace freeze karo!"),
        ("Bina login ke {ep} se customer emails leak ho rahe hain", "API pe bina auth ke doosre clients ka data aa raha hai. Turant endpoint band karo P0!"),
        ("Owner account hijack ho gaya, recovery email badal diya", "15 minute pehle attacker ne owner access le liya aur baaki sabhi admins ko remove kar diya!"),
        ("Ek unknown OAuth app saare security tickets padh raha hai", "Bina permission ke koi third-party app connect ho gaya hai. Sabhi sessions abhi revoke karo."),
        ("Live credential stuffing se 2 agent accounts compromised", "Hazaaron login requests aa rahi hain per minute aur do accounts hack lag rahe hain."),
    ],
    ("hinglish", "account", "low"): [
        ("Workspace ka display name badalna hai", "Company rebrand hui hai, settings mein workspace naam kahan se update hoga?"),
        ("Agents ke liye bilingual signature kaise lagayein", "Har agent profile mein default Hindi + English signature set karne ka option kahan hai?"),
        ("Ek customer ke 2 profiles merge karne hain", "Customer ne personal aur work dono email se ticket dala hai, history merge ho sakti hai kya?"),
        ("Timezone IST (Asia/Kolkata) kaise set karein", "Saare timestamps UTC dikh rahe hain, Indian time default kaise hoga?"),
        ("Low priority tickets ka sound mute karna hai", "Kya sirf critical tickets ke liye desktop chime on rakh sakte hain?"),
        ("Purani queue archive karne ka tarika", "Ek purani queue ab use nahi hoti, usko delete kiye bina hide kar sakte hain kya?"),
    ],
    ("hinglish", "account", "medium"): [
        ("Naye agent ka invite link time se pehle expire", "Kal hi invite bheja tha aur aaj link expired bol raha hai jabki 24 hours bhi nahi hue."),
        ("2FA SMS OTP 10 minute late aa raha hai", "Jab tak phone pe OTP aata hai tab tak portal pe timeout ho jata hai."),
        ("Supervisor role ke baad bhi invoice access nahi", "Teammate ko Billing Supervisor banaya fir bhi invoices page pe permission denied aa raha hai."),
        ("Profile email change karne pe link nahi aa raha", "Naya email update kar raha hoon par confirmation mail inbox mein nahi pahunch raha."),
        ("Deleted intern abhi bhi dropdown mein dikh raha", "Last week remove kar diya tha fir bhi ticket assign list mein naam aa raha hai."),
        ("Profile photo upload pe error aa raha hai", "Normal 200KB JPEG photo upload karne pe invalid file format bol raha hai."),
    ],
    ("hinglish", "account", "high"): [
        ("Naya phone liya aur 2FA backup codes kho gaye", "Admin account mein login nahi ho raha kyunki authenticator purane phone mein reh gaya. Jaldi reset karo."),
        ("Verification mein naya {plan} account lock ho gaya", "Aaj hi account banaya aur team invite karte hi account suspended dikhane laga."),
        ("Har 5 minute mein sabhi agents logout ho rahe hain", "Session cookie turant expire ho rahi hai, agents reply type karte karte bahar ho rahe hain."),
        ("Ownership transfer pe 403 error aa raha hai", "Current owner kal leave pe ja rahe hain aur transfer button 403 de raha hai."),
        ("{city} mein kisi ko bhi login OTP nahi aa raha", "Subah se Jio/Airtel pe ek bhi 2FA SMS nahi aaya, poori team atki hui hai."),
        ("Galti se aakhri admin ki permission hat gayi", "Role edit karte waqt ekmatra admin read-only ho gaya, ab settings koi nahi khol pa raha."),
    ],
    ("hinglish", "account", "critical"): [
        ("SSO on karte hi poori company lockout ho gayi!", "Sabhi 40 agents aur admins bahar ho gaye hain, invalid tenant error aa raha hai. Kaam thap hai!"),
        ("Owner account disable hone se saari APIs ruk gayin", "Primary owner account achanak disabled dikh raha hai aur saare automations band ho gaye."),
        ("Live outage ke beech on-call lead ka 2FA atka hai", "System down hai aur security lead login nahi kar pa rahe, turant identity verify karke kholo!"),
        ("Login karne par empty workspace khul raha hai", "Hamara live production data gayab dikh raha hai aur ek naya khali account khul raha hai!"),
        ("Morning shift ke 45 agents login nahi kar pa rahe", "Sabko 'Account not provisioned' dikh raha hai, customer queue bhar gayi hai."),
        ("False fraud flag se 12 accounts ek saath lock", "5 min pehle poori team ke logins block ho gaye. Turant reactivate karo please!"),
    ],
    ("hinglish", "other", "low"): [
        ("Mast UI hai, bas keyboard triage mode bhi add karo", "Workspace bahut clean aur fast hai! Future mein j/k keys se ticket switch ho toh maza aa jaye."),
        ("{city} se reseller partnership ke liye inquiry", "Hum {city} mein IT agency chalate hain aur aapka partner program samajhna chahte hain."),
        ("Naya queue sidebar design kaafi sahi laga", "Left sidebar mein counts dekhna bahut easy ho gaya hai, good job team."),
        ("Product roadmap webinar ka invite mil sakta hai", "Upcoming multilingual features ke preview call mein join karna chahte the."),
        ("Indian fintech clients ki case study chahiye", "Compliance team ko dikhane ke liye kuch fintech case studies bhej sakte hain kya?"),
        ("Monthly SLA report ka Excel template hai kya", "Management ko dikhane ke liye koi sample SLA dashboard template share karoge?"),
    ],
    ("hinglish", "other", "medium"): [
        ("Zendesk se 15,000 tickets migrate karne hain", "Agle mahine shift karne ka plan hai, bulk import ke liye recommended JSON format bhejiye."),
        ("Hindi aur Banglish routing rules ka training", "Enterprise onboarding mein regional language rules set karna bhi sikhate hain kya?"),
        ("QA testing ke liye sandbox workspace chahiye", "Hamari dev team ko webhooks test karne ke liye ek non-prod environment chahiye."),
        ("15 naye agents ke liye onboarding session", "{city} mein nayi team join hui hai, 45 minute ka walkthrough schedule kar dijiye."),
        ("Custom domain CNAME verification 6 ghante se pending", "DNS record subah add kar diya tha, portal mein abhi bhi pending dikha raha hai."),
        ("Legal team ko DPA pe sign chahiye", "Data Processing Addendum attach kiya hai, iss hafte sign karke return kar dijiye."),
    ],
    ("hinglish", "other", "high"): [
        ("Purana helpdesk kal band hoga aur import fail ho raha", "48 ghante bache hain aur bulk JSON import aadhe pe ruk gaya bina clear error ke. Help karo!"),
        ("Kal subah RFP deadline hai, urgent call chahiye", "Final vendor selection se pehle on-prem deployment ka confirmation chahiye."),
        ("Kal 10 AM tak India data residency letter chahiye", "External auditor ko kal subah tak data India mein store hone ka signed proof chahiye."),
        ("Custom portal ka SSL certificate expire ho gaya", "Customers support site khol rahe hain toh browser warning dikha raha hai."),
        ("Renewal se pehle account manager phone nahi utha rahe", "Friday se pehle {plan} upgrade final karna hai, please urgent callback karwao."),
        ("Legal hold ke liye aaj shaam tak raw data archive", "Ek specific domain ke saare tickets aaj EOD tak export karke dene hain."),
    ],
    ("hinglish", "other", "critical"): [
        ("Portal SSL error se ek bhi customer ticket nahi aa raha!", "Custom domain pe 'connection is not private' aa raha hai, poora public support band hai!"),
        ("Regulatory notice aaya hai, 1 ghante mein response chahiye", "Trust & legal team ko turant connect karwao, compliance deadline hai."),
        ("30 min mein go-live hai aur domain provisioning atka hai", "50,000 users ke liye portal live karna hai 30 minute mein, engineering help bhejo!"),
        ("2 ghante se lagatar SLA breach pe executive call chahiye", "Leadership turant incident bridge call chahti hai."),
        ("Live migration mein test data production queue mein aa gaya", "Galti se 500 test tickets live queue mein merge ho gaye, abhi rollback karo!"),
        ("Social media pe portal errors viral ho rahe hain", "Turant official status update do taaki hum clients ko reply kar sakein."),
    ],

    # ---------------- BANGLISH (ROMANISED BANGLA) ----------------
    ("banglish", "billing", "low"): [
        ("Dada {inv} er GST invoice copy pathaben", "Amader {plan} plan er {inv} invoice er PDF copy dorkar chilo month-end accounting er jonne."),
        ("Billing email kivabe change korbo", "Next month theke invoice gulo amar accountant er email e pathate chai, settings kothay ache?"),
        ("Annual {plan} plan e discount pabo ki", "Monthly theke yearly switch korle ki 20% off automatic lagbe?"),
        ("{inv} receipt e SAC code dewa thake ki", "Audit er jonne SAC code mention thaka dorkar, ektu confirm korben please."),
        ("2to seat komiyechi, credit kobe adjust hobe", "Last week 2jon agent remove korechi, prorated taka next bill e bad jabe to?"),
        ("Vendor registration er jonne GST/PAN copy lagbe", "Renewal er age amader finance team apnader bank details ar GST certificate chaiche."),
    ],
    ("banglish", "billing", "medium"): [
        ("{inv} invoice e purono office address esche", "Last month address update korechilam kintu {inv} e purono address dekhache. Please thik kore din."),
        ("{pay} payment er receipt download hocche na", "INR {amt} pay kore diyechi kintu Download PDF click korle blank page asche."),
        ("Promo code dilam tao puro INR {amt} kete niyeche", "{plan} upgrade er somoy partner code diyechilam kintu discount hoyni. Ektu check korun."),
        ("Notun {pay} card add korte parchi na", "Billing settings e notun card save korte gele page khali ghurche."),
        ("Bill e 2to extra seat charge koreche", "Amader 6jon active user ache kintu {inv} te 8jon er INR {amt} charge hoyeche."),
        ("Auto-pay mandate ekhono pending dekhache", "Kalkei {pay} theke mandate approve korechi kintu portal e pending likha asche."),
    ],
    ("bangla_dummy" if False else "banglish", "billing", "high"): [
        ("Amar {pay} theke INR {amt} dubar kete niyeche", "Plan renew korar somoy 2 minute er moddhe dubar INR {amt} debit hoyeche. Ajkei ekta refund korun please."),
        ("Amar payment katche kintu subscription active hoyni", "Sokal e {pay} diye INR {amt} diyechi, bank theke message esche, kintu workspace Free hoye geche!"),
        ("Payment failed dekhalo kintu taka kete niyeche", "{pay} checkout page timeout hoye gelo ar amar account theke INR {amt} kete niyeche. Taratari active korun."),
        ("NEFT korar por o suspension warning esche", "3 din age {inv} transfer korechi tao kal account lock hobar mail aslo keno?"),
        ("Urgent 5ta seat kinte parchi na gateway error", "Bikel e client demo ache kintu sob card decline dekhache billing portal e."),
        ("{inv} e bhul kore extra tax add hoyeche", "Amader company {city} te register kora, tao GST er sathe foreign tax keno laglo? Ajkei thik korun."),
    ],
    ("banglish", "billing", "critical"): [
        ("Payment korar por o puro workspace lock hoye geche!", "Last week {inv} (INR {amt}) diyechi tarpor o 10 min age puro system suspend hoye gelo. Sob agent atke geche!"),
        ("Corporate card theke ojana INR {amt} kete niyeche", "Amader {pay} statement e Cehpoint theke unknown INR {amt} charge dekha jacche. Ekhoni billing bondho korun!"),
        ("2 ghontay contract sesh ar payment page crash korche", "Renewal korte jachi {pay} diye kintu fatal error asche. Live support bondho hoye jabe!"),
        ("1 ghontar moddhe 4bar INR {amt} charge hoyeche", "System error e porpor 4bar taka kete niyeche. Ekhoni auto-charge bondho kore refund korun!"),
        ("Billing API {ep} e {code} error asche", "Live settlement er somoy sob call {code} ferot dichhe, boro loss hocche."),
        ("INR {amt} pay korar sathe sathe account suspend", "{pay} diye payment korlam ar {plan} chalu na hoye puro company login block hoye gelo!"),
    ],
    ("banglish", "technical", "low"): [
        ("Choto ekta UI overlap ache filter dropdown e", "Firefox 1280px screen e status dropdown ta export button er opor ektu uthe jacche."),
        ("{ep} pagination niye choto proshno", "Docs e pelam na—{ep} ki cursor pagination support kore naki sudhu page/limit?"),
        ("Audit log scrollbar ta ektu flicker korche", "Windows Chrome e horizontal scrollbar ta majhe majhe halka kapche."),
        ("Webhook created_at UTC te ashe ki", "Ektu confirm korben ki webhook timestamp sobsomoy UTC ISO-8601 format e thake?"),
        ("CSV export e column order change kora jay ki", "Monthly report download korar somoy kon kon column thakbe seta select kora jabe?"),
        ("Keyboard shortcuts er list pawa jabe ki", "Agent workspace e fast kaj korar jonne shortcut list ta share korle bhalo hoy."),
    ],
    ("banglish", "technical", "medium"): [
        ("30 diner besi CSV export 45% e atke jacche", "Boro date range diye ticket export korte gele download majhpothe fail hoye jacche."),
        ("Webhook events 20 minute late e asche", "Kalkei bikel theke {ep} er notification gulo amader server e 20 min delay te asche."),
        ("Hyphen thaka ticket number partial search e asche na", "Puro ID likhle pawa jay kintu majher ongsho diye search korle empty dekhay."),
        ("{ep} theke rate-limit header gayeb hoye geche", "Tuesday update er por theke X-RateLimit-Remaining header ar asche na."),
        ("2 MB er boro PDF inline preview hocche na", "Customer PDF upload korle broken icon dekhache, tobe download korle khulche."),
        ("Analytics page load hote 15 second lagche", "Age 2 second e khulto, ekhon weekly queue chart khub slow load hocche."),
    ],
    ("banglish", "technical", "high"): [
        ("{ep} endpoint e sokal theke {code} error asche", "11 AM theke amader 40% API request {code} error dichhe. Please server logs check korun."),
        ("Customer email theke notun ticket toiri hocche na", "Sokal theke inbound email sync bondho hoye ache, onek urgent ticket jome geche."),
        ("SSO login er por 500 error dekhache", "Ordhek agent Okta login korar por ei 500 server error pacche."),
        ("Portal e screenshot upload kora jacche na", "Customer ra PNG ba PDF attach korlei unexpected storage error asche."),
        ("WebSocket live updates kaj korche na", "Notun ticket dekhte hole agent der prottek minute e page refresh korte hocche."),
        ("CRM sync 3 ghonta dhore 0% e atke ache", "Sokal 9ta theke kono ticket status CRM e update hoyni."),
    ],
    ("banglish", "technical", "critical"): [
        ("Puro outage: {ep} sob traffic e {code} dichhe!", "100% production API call {ep} e {code} error dichhe. Amader support portal puro down!"),
        ("Login korlei white screen crash hocche", "{city} office er sob agent login korar sathe sathe blank white screen ar JS error dekhche."),
        ("Export file e onno client er data chole esche!", "Ticket export korlam ar dekhi onno workspace er customer messages! P0 issue ekhoni thik korun!"),
        ("Auth service {code} dichhe, keu login korte parche na", "60jon agent er keu dhukte parchen na, {ep} puro timeout hocche."),
        ("Ticket table 5 min e Chrome crash korche", "Ajker update er por tab ta 4 GB RAM niye hang kore crash hoye jacche."),
        ("Webhook loop amader server down kore diyeche", "Apnader system second e 50bar same webhook pathiye amader API crash koriye diyeche!"),
    ],
    ("banglish", "security_incident", "low"): [
        ("Vendor audit er jonne SOC2 report lagbe", "Hi team, NDA er under e apnader latest SOC2 Type II report ta share korben ki?"),
        ("Office VPN IP te login restrict korbo kivabe", "Chai je agent ra sudhu {city} office VPN IP thekei login koruk, setting ta kothay?"),
        ("Deleted ticket backup e kotodin thake", "Ticket delete korar por encrypted backup theke file kotodine purge hoy?"),
        ("TLS 1.1 off ache kina confirm korun", "Security scanner e check korar jonne janate hobe je sudhu TLS 1.2+ chalu ache."),
        ("Security report er jonne PGP key ache ki", "Responsible disclosure pathanor jonne apnader public PGP key ta deben please."),
        ("{plan} tier e audit log retention kotodin", "Login ar role change er log kotodin porjonto portal e save thake?"),
    ],
    ("banglish", "security_incident", "medium"): [
        ("Spam ar phishing ticket filter bypass korche", "Disposable domain theke 15ta suspicious link wala ticket esche. Spam filter kora korun."),
        ("Purono employee r API token ekhono active", "1 ghonta age user deactivate korechi kintu log e ekhono polling dekhache."),
        ("{city} theke ojana device {dev} login alert", "Amader ek admin {city} theke {dev} e login notification peyechen jeta unar noy."),
        ("Weak password allow korche signup e", "Notun agent ra sudhu 6 character er simple password dite parche, strict rule lagan."),
        ("Staging log e ekta API key leak hoyechilo", "Amra key rotate korechi, just confirm korun je purono token ekhoni block hoyeche."),
        ("Cehpoint er name fake billing email esche", "Ekjon client ke card verify korar fake email pathiyeche keu, headers attach korlam."),
    ],
    ("banglish", "security_incident", "high"): [
        ("Admin account e brute-force attack cholche", "Last 5 minute e foreign IP theke 120bar wrong password try hoyeche primary admin email e."),
        ("Rat 3tey ojana API key 'sync-bot-99' toiri hoyeche", "Settings e ekta unknown key dekhlam. Delete kore diyechi, please access logs check korun."),
        ("Ticket subject e XSS script run hoyeche", "Ekta ticket er subject e script tag chilo jeta agent er browser e popup khule diyeche."),
        ("{dev} theke rate 4,000 email export hoyeche", "Office time er baire {dev} theke bulk customer data download dekhache audit log e."),
        ("Webhook secret leak howar bhoy ache", "Bhul kore repo te secret commit hoye geche mone hoy. Urgent rotation ar audit lagbe."),
        ("CEO r account e password reset flood asche", "Porpor reset email asche ar keu phone number change korar try koreche."),
    ],
    ("banglish", "security_incident", "critical"): [
        ("Dada amar account e keu login koreche please block korun!", "Keu {dev} theke dhuke 2FA off kore customer data export korche! Ekhoni workspace lock korun!"),
        ("Admin queue te extortion message ar queue delete", "Compromised token diye keu queue delete korche. Muhurter moddhe sob session freeze korun!"),
        ("Login charai {ep} theke client data leak hocche!", "Without auth API call korle onno customer er email beriye asche! P0 security bug ekhoni bondho korun!"),
        ("Owner account hijack hoye recovery email change", "15 min age attacker owner account niye sob admin ke remove kore diyeche!"),
        ("Ojana OAuth app sob security ticket porche", "Permission chara ekta third-party app connect hoyeche. Ekhoni sob token revoke korun!"),
        ("Credential stuffing attack e 2to agent account hacked", "Hazar hazar login attempt asche per minute ar dujon agent er account compromised lagche."),
    ],
    ("banglish", "account", "low"): [
        ("Workspace display name kivabe change korbo", "Company rebrand hoyeche, settings e naam kothay update korbo ektu bolben."),
        ("Agents der jonne bilingual signature setup", "Prottek agent er profile e Bangla ar English signature eksathe rakha jay ki?"),
        ("Ek customer er 2to profile merge korbo", "Customer personal ar office duto mail thekei ticket diyechen, history merge kora jabe?"),
        ("Timezone IST (Asia/Kolkata) set korte chai", "Sob somoy UTC dekhache, default Indian time kivabe korbo?"),
        ("Low priority ticket er sound bondho korbo", "Sudhu critical ticket asle chime bajbe erokom setting ache ki?"),
        ("Purono queue archive korar niyom", "Ekta purono queue ar kaje lage na, delete na kore hide kora jay ki?"),
    ],
    ("banglish", "account", "medium"): [
        ("New agent invite link 24h er agei expired", "Kalkei invite pathalam ar ajkei link expired dekhache."),
        ("2FA SMS OTP 10 minute late e asche", "Phone e OTP ashar agei browser e code expire hoye jacche."),
        ("Supervisor role dilam tao invoice dekhte parche na", "Billing Supervisor role dewar por o teammate permission denied error pacche."),
        ("Primary email change korar confirmation asche na", "Notun email dilam kintu verification mail inbox e pouchacche na."),
        ("Deleted intern ekhono dropdown e dekhache", "Last week remove korechi tao ticket assign list e naam asche."),
        ("Profile photo upload korle invalid format bolche", "200KB normal JPEG picture dichi tao error dekhache."),
    ],
    ("banglish", "account", "high"): [
        ("Notun phone neoway 2FA backup code hariye geche", "Authenticator purono phone e chilo, admin login korte parchi na. Please taratari 2FA reset korun."),
        ("Verification er somoy notun {plan} account locked", "Ajkei account khule team add korlam ar sathe sathe suspended dekhalo."),
        ("Prottek 5 minute e sob agent logout hoye jacche", "Session cookie tikche na, customer reply likhte likhte logout hoye jacche."),
        ("Ownership transfer korte gele 403 error asche", "Current owner kal chuti te jachen ar transfer button 403 dichhe."),
        ("{city} te karor phone e OTP asche na!", "Sokal theke Jio/Airtel e ektao 2FA SMS asche na, login korte parchi na khub problem hocche."),
        ("Bhul kore ekmatro admin er permission chole geche", "Role edit korte giye last admin o agent hoye geche, keu settings khulte parchen na."),
    ],
    ("banglish", "account", "critical"): [
        ("SSO on korar por puro company lockout hoye geche!", "Sob 40jon agent ar admin baire, invalid tenant error asche. Support desk puro bondho!"),
        ("Owner account disable hoye sob API bondho", "Primary owner achanak disabled hoye geche ar sob automation theme geche!"),
        ("Live outage er moddhe on-call engineer er 2FA block", "System down kintu security lead login korte parchen na. Ekhoni access khule din!"),
        ("Login korle ekdom khali notun workspace khulche", "Amader production data kothay gelo? Khali empty account dekhache!"),
        ("Morning shift er 45jon agent login korte parchen na", "Sobar 'Account not provisioned' error asche, queue bhore jacche!"),
        ("Bhul fraud flag e 12ta account eksathe lock", "5 min age sobar login block hoye gelo. Taratari reactivate korun please!"),
    ],
    ("banglish", "other", "low"): [
        ("UI khub sundor, keyboard triage mode dile darun hobe", "Interface khub fast ar clean! Future e j/k shortcut thakle aro bhalo lagbe."),
        ("{city} theke reseller partnership er khoj", "Amra {city} te IT agency chalai, apnader partner program niye kotha bolte chai."),
        ("Notun queue sidebar design ta darun hoyeche", "Left sidebar e count dekhte khub subidha hocche, bhalo kaj team."),
        ("Product roadmap webinar e join korte chai", "Upcoming multilingual feature preview call er invite pathaben ki?"),
        ("Indian fintech case study lagbe", "Compliance team ke dekhanor jonne kichu fintech case study share korben please."),
        ("Monthly SLA report Excel template ache ki", "Management er jonne ready SLA template thakle pathaben."),
    ],
    ("banglish", "other", "medium"): [
        ("Zendesk theke 15,000 ticket migrate korbo", "Next month shift korbo, bulk import er exact JSON format ta share korben please."),
        ("Banglish ar Hinglish routing rule setup guidance", "Enterprise onboarding e ki regional language rules banano sekhano hoy?"),
        ("QA testing er jonne sandbox workspace lagbe", "Dev team webhook test korar jonne ekta non-prod environment chaiche."),
        ("15jon notun agent er jonne training session", "{city} te notun team join koreche, 45 min er ekta walkthrough schedule korun."),
        ("Custom domain CNAME 6 ghonta dhore pending", "Sokal e DNS record add korechi kintu ekhono verification pending dekhache."),
        ("Legal team er jonne DPA sign dorkar", "Attached Data Processing Addendum e ei week e sign kore pathaben please."),
    ],
    ("banglish", "other", "high"): [
        ("Purono helpdesk 48h e bondho hobe ar import fail korche", "Bulk JSON import majhpothe theme geche kono clear error chara. Urgent help lagbe!"),
        ("Kal sokale RFP deadline, urgent callback chai", "Final vendor selection er age on-prem option niye confirm korte hobe."),
        ("Kal 10 AM er moddhe India data residency proof lagbe", "External auditor kal sokalei written confirmation cheyechen."),
        ("Custom portal er SSL certificate expire hoye geche", "Customer ra site khullei browser e security warning dekhche."),
        ("Renewal er age account manager ke pacchi na", "Friday r age {plan} upgrade final korte hobe, urgent call korun."),
        ("Legal hold er jonne ajkei raw archive export lagbe", "Ekta specific domain er sob ticket aj EOD r moddhe export korte hobe."),
    ],
    ("banglish", "other", "critical"): [
        ("Portal SSL error e keu ticket submit korte parchen na!", "Custom domain e privacy error asche, puro public support form bondho!"),
        ("Regulatory notice esche, 1 ghontar moddhe response chai", "Legal & trust team er sathe ekhoni connect koriye din please!"),
        ("30 min e go-live ar domain provisioning atke ache", "50,000 user er jonne live korbo 30 minute e, engineering help pathan!"),
        ("2 ghonta dhore SLA breach niye executive call lagbe", "Leadership ekhoni incident call chaiche."),
        ("Migration e test data live queue te dhuke geche!", "Production queue te bhul kore 500 test ticket merge hoye geche, ekhoni rollback korun!"),
        ("Portal error niye social media te post hocche", "Ekhoni official status update din jate amra customer der janate pari!"),
    ],
}


def generate_dataset(seed: int = 42) -> List[dict]:
    rng = random.Random(seed)
    base_time = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc)
    records: List[dict] = []
    idx = 0

    for lang, script in LANGUAGES:
        names = NAMES_BY_REGION[lang]
        for category in CATEGORIES:
            for urgency in URGENCIES:
                variants = TEMPLATES[(lang, category, urgency)]
                assert len(variants) == 6, f"Expected 6 variants for {(lang, category, urgency)}"
                for v_i, (subj_tpl, body_tpl) in enumerate(variants):
                    idx += 1
                    ctx = {
                        "inv": f"INV-2026-{1000 + idx}",
                        "plan": rng.choice(PLANS),
                        "amt": rng.choice(AMOUNTS),
                        "pay": rng.choice(PAYMENT_METHODS),
                        "ep": rng.choice(ENDPOINTS),
                        "code": rng.choice(HTTP_CODES),
                        "city": rng.choice(CITIES),
                        "dev": rng.choice(DEVICES),
                    }
                    customer_name = names[(idx + v_i) % len(names)]
                    email_local = ROMAN_NAMES_POOL[(idx + v_i) % len(ROMAN_NAMES_POOL)]
                    email_domain = EMAIL_DOMAINS[(idx + v_i) % len(EMAIL_DOMAINS)]
                    created_at = base_time + timedelta(
                        minutes=rng.randint(0, 60 * 24 * 8),
                        seconds=rng.randint(0, 59),
                    )
                    records.append(
                        {
                            "external_id": f"SYN-{idx:04d}",
                            "customer_name": customer_name,
                            "customer_email": f"{email_local}.{idx}@example.{email_domain.split('.')[-1]}",
                            "subject": subj_tpl.format(**ctx),
                            "body": body_tpl.format(**ctx),
                            "language": lang,
                            "script": script,
                            "category": category,
                            "urgency": urgency,
                            "created_at": created_at.isoformat(),
                        }
                    )

    rng.shuffle(records)
    return records


def main() -> None:
    records = generate_dataset(seed=42)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as fh:
        json.dump(records, fh, ensure_ascii=False, indent=2)

    lang_counts = Counter(r["language"] for r in records)
    script_counts = Counter(r["script"] for r in records)
    cat_counts = Counter(r["category"] for r in records)
    urg_counts = Counter(r["urgency"] for r in records)
    unique_bodies = len({(r["subject"], r["body"]) for r in records})

    print(f"Generated {len(records)} synthetic tickets -> {OUTPUT_PATH}")
    print(f"Unique (subject, body) pairs: {unique_bodies}")
    print(f"Languages: {dict(lang_counts)}")
    print(f"Scripts: {dict(script_counts)}")
    print(f"Categories: {dict(cat_counts)}")
    print(f"Urgencies: {dict(urg_counts)}")


if __name__ == "__main__":
    main()
