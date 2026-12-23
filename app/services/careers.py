"""Careers: the open roles shown on /careers, and the applications people send from them (app/api/careers.py).

    applications       one per person per role: name, email, phone, answers, status, notes. Applying again for the same
                       role updates it (and replaces the CV) instead of adding a second one.
    application_files  where the CV is (PDF, DOC or DOCX, 5 MB at most), kept apart so lists never load it. The file
                       itself goes to the R2 (or S3) bucket, privately (app/object_storage.py private_target): a long
                       random name, never public, read back only by the server for a platform admin. Only when no
                       bucket is set up, or the upload fails, is it kept in the database ("data"); move_cvs_to_storage
                       moves those to the bucket once it works.

Roles live here, in ROLES: to open one, add it (and its slug to ROLE_ORDER). A role we hired for has "open": False and
"filled": True; a position closed without a hire has "open": False and "closed": True. Both remain on /careers without
an application form or a job listing for Google. "posted" is the day a role went up (POSTED when it has none). The words are US
English, for the people the calling and sales roles talk to."""
import logging
import re
import secrets
from datetime import date, timedelta

from bson.binary import Binary
from pymongo import ASCENDING, DESCENDING

from app.models import db
from app.utils import object_storage

log = logging.getLogger(__name__)

applications = db.db.applications
application_files = db.db.application_files

UPDATED = date(2026, 12, 14)
POSTED = date(2026, 12, 7)        # a role's posted date when it doesn't give its own
MAX_CV = 5 * 1024 * 1024
STATUSES = ("new", "shortlisted", "interview", "offer", "hired", "rejected")
STATUS_LABEL = {"new": "New", "shortlisted": "Shortlisted", "interview": "Interview", "offer": "Offer",
                "hired": "Hired", "rejected": "Rejected"}
EXPERIENCE = ("Less than 1 year", "1–2 years", "3–5 years", "6–9 years", "10+ years")
START = ("Right away", "Within 2 weeks", "Within a month", "In 1–3 months")
# the applicant picks the currency of their expected pay; it's saved with the amount ("PKR 150,000")
CURRENCIES = ("PKR", "USD", "CAD", "GBP", "EUR", "AUD", "INR", "PHP", "Other")
PER_IP_HOUR = 5               # applications from one address in an hour (all roles)
# Where the work is. Roles are on-site at the office unless marked "remote": True (then from anywhere).
OFFICE = {"area": "Johar Town", "city": "Lahore", "region": "Punjab", "country": "PK", "country_name": "Pakistan"}
# Countries a remote role's applicants may live in (e.g. ["USA"]) for Google's job listing; empty: anywhere.
APPLICANT_COUNTRIES: list[str] = []
EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")

TEAMS = {"sales": "Sales", "engineering": "Engineering", "quality": "Quality", "growth": "Business development",
         "people": "People & HR"}
TYPES = {"Full-time": "FULL_TIME", "Part-time": "PART_TIME", "Internship": "INTERN"}   # -> JobPosting employmentType


def where(r, long=False):
    """A role's location for the pages: "On-site, Lahore" or "Remote" (long: with the area, or "from anywhere")."""
    if r.get("remote"):
        return "Remote, from anywhere" if long else "Remote"
    return f"On-site, {OFFICE['area']}, {OFFICE['city']}" if long else f"On-site, {OFFICE['city']}"


ROLES = {
    "sales-lead": {
        "title": "Sales Lead", "team": "sales", "type": "Full-time", "openings": 1, "open": False, "filled": True,
        "summary": "Lead our calling team: set the targets, coach the calling agents, own the pipeline, and close the bigger accounts yourself.",
        "about": "Reyoz sells an AI receptionist to roofers and other home-service businesses in the US. You run the team that "
                 "finds them and books the demos: calling agents and a closer. You set daily targets, "
                 "sharpen the call scripts with what you hear on the phones, and make sure every lead is followed up.",
        "do": ["Set daily and weekly targets for calls, conversations and booked demos, and hit them as a team",
               "Coach the calling agents: listen to calls, give feedback the same day, run short role-plays",
               "Own the pipeline in our CRM: every lead has a next step and a date",
               "Improve the call and email scripts from what objections you hear most",
               "Close the bigger accounts (several locations) yourself",
               "Report numbers every week: dials, conversations, demos booked, demos held, customers won"],
        "need": ["3+ years in B2B sales to small businesses, with at least 1 year leading callers or SDRs",
                 "Experience selling to US customers, by phone and video call",
                 "Clear, confident spoken and written English",
                 "Comfortable with numbers: you know your team's conversion rates without looking them up",
                 "Organized: nothing falls through the cracks in your CRM"],
        "nice": ["Sold software (SaaS) or services to contractors, roofers or home-service trades",
                 "Built a sales team or a calling process from scratch"],
        "question": "Tell us about a team you led: how many people, what they sold, and the numbers you hit.",
    },
    "closer": {
        "title": "Sales Closer", "team": "sales", "type": "Full-time", "openings": 1, "open": False, "closed": True,
        "summary": "Run the demos our calling team books, show business owners Reyoz answering a real call, and turn them into paying customers.",
        "about": "Our calling agents book video calls with roofing and home-service business owners. You run those calls: find out "
                 "how many calls they miss, show Reyoz answering one live, answer the hard questions honestly, and close. "
                 "Then you hand each new customer to onboarding so they go live the same week.",
        "do": ["Run 4 to 8 demos a day by video call with US business owners",
               "Find the owner's real problem: missed calls, slow replies, after-hours leads",
               "Show the product live and handle objections (price, \"will callers know it's AI?\", \"I already have voicemail\")",
               "Close on the call or set a firm next step, and follow up until there's a yes or a no",
               "Hand new customers to onboarding with clear notes",
               "Keep every deal up to date in the CRM"],
        "need": ["2+ years closing deals by phone or video call, ideally with US small business owners",
                 "A track record you can show: deals closed, close rate, average deal size",
                 "Excellent spoken English and a calm, confident manner",
                 "Able to work US business hours (a night shift in Pakistan)"],
        "nice": ["Sold to contractors, roofers, HVAC, plumbers or other trades",
                 "Sold a monthly subscription product"],
        "question": "What was your close rate in your last sales job, and what were you selling?",
    },
    "appointment-setter": {
        "title": "Appointment Setter", "team": "sales", "type": "Full-time", "openings": None, "open": False,
        "summary": "Call roofing and home-service businesses, find the ones who miss calls, and book them a demo with our closer.",
        "about": "You're the first voice a business owner hears from Reyoz. You call roofers and other home-service "
                 "businesses in the US, find out whether they're missing calls and leads, and book the interested ones "
                 "into a demo with our closer. Short, friendly calls, a lot of them, every day.",
        "do": ["Make a high volume of outbound calls a day from our lead lists",
               "Ask a few quick questions to qualify each business",
               "Book qualified owners into the closer's calendar and confirm the day before",
               "Follow up by email and text after the call",
               "Log every call and outcome in the CRM"],
        "need": ["1+ year of outbound calling to US customers (sales, appointment setting or lead generation)",
                 "Clear spoken English and a friendly, upbeat voice",
                 "You can hear \"no\" fifty times a day and still sound good on the next call",
                 "Able to work US business hours (a night shift in Pakistan)"],
        "nice": ["Booked appointments for contractors, home services or a software company",
                 "Used a dialer and a CRM (HubSpot, GoHighLevel, Close or similar)"],
        "question": "How many outbound calls a day have you made in past jobs, to which country, and how many appointments did you book a week?",
    },
    "calling-agent": {
        "title": "Calling Agent", "team": "sales", "type": "Full-time", "openings": None,
        "summary": "Make our outbound calls: first calls to new leads, follow-ups after emails, call-backs, and checking that our lead details are right.",
        "about": "Calling agents keep our pipeline moving. You make first calls to new leads, call back people who replied "
                 "to an email or asked for a call, re-engage leads that went quiet, and confirm each business's details "
                 "(owner's name, best number, email), and book interested owners into a demo with our closer.",
        "do": ["Make first calls to new leads and follow-up calls after our emails",
               "Call back anyone who asked for a call, the same day",
               "Check and correct each lead's details: owner's name, phone, email, website",
               "Book interested owners into the closer's calendar with short notes, and confirm the day before",
               "Log every call in the CRM"],
        "need": ["Experience in an outbound call center or a sales calling team, ideally with US customers",
                 "Clear spoken English and a polite, professional manner",
                 "Accurate with details: names, numbers and notes",
                 "Able to work US business hours (a night shift in Pakistan)"],
        "nice": ["Called US small businesses before",
                 "Used a dialer and a CRM"],
        "question": "Describe your calling experience: which company, what kind of calls, and how many a day.",
    },
    "telephony-engineer": {
        # Kept general on purpose: the page is public, so it names no part of how our calls work, nor the tools and
        # providers behind them. The details come up in the interview.
        "title": "Software Engineer, Telephony & Voice", "team": "engineering", "type": "Full-time", "openings": 1, "remote": True, "open": False, "filled": True,
        "summary": "Join the engineering team behind the phone side of Reyoz.",
        "about": "Reyoz's AI receptionist answers real phone calls for businesses, every day and night. We're looking for an "
                 "experienced engineer with a background in telephony and voice to join our engineering team. We'll go "
                 "through the work, the team and how we build in the interview.",
        "question": "Tell us about the telephony or voice work you're proudest of: what it did and the hardest problem you solved.",
    },
    "full-stack-engineer": {
        "title": "Full Stack Engineer", "team": "engineering", "type": "Full-time", "openings": 1, "remote": True, "open": False, "filled": True,
        "posted": date(2026, 12, 11),
        "summary": "Build features end to end, from the database to the dashboard: leads, bookings, billing and the tools business owners rely on.",
        "about": "Reyoz turns phone calls and website chats into leads and bookings for business owners. You build features across "
                 "the whole product: the API, the data, the background jobs and the screens owners use every day. You ship small "
                 "changes often, test them properly and look after them once they're live.",
        "do": ["Design and build features end to end, from the API and data to the screens",
               "Connect the product to outside services: calendars, payments, email and the like",
               "Write automated tests for what you build and keep every release safe",
               "Find and fix bugs and slow spots in production",
               "Review code and help keep the codebase simple"],
        "need": ["4+ years building web applications end to end, in production",
                 "Strong Python or another backend language, and solid JavaScript",
                 "Experience with databases (document or SQL) and designing data that stays fast as it grows",
                 "Worked with third-party APIs, webhooks and OAuth sign-in",
                 "Good written English: we work remotely and write things down"],
        "nice": ["Built a SaaS product with subscription billing",
                 "Shipped features that use AI or large language models",
                 "Owned features from idea to release in a small team"],
        "question": "Tell us about a feature you built end to end: what it did, how you built it, and what you'd do differently.",
    },
    "frontend-developer": {
        "title": "Frontend Developer", "team": "engineering", "type": "Full-time", "openings": 1, "remote": True, "open": False, "filled": True,
        "posted": date(2026, 12, 11),
        "summary": "Build the screens business owners use every day: the Reyoz dashboard, the chat widget on their websites and our own site.",
        "about": "Business owners set up Reyoz, read their leads and listen to their calls in our dashboard, and their customers "
                 "talk to it through a chat and voice widget on the owner's own website. You build and improve those screens so "
                 "they're fast, clear and work on any phone or browser.",
        "do": ["Build new dashboard features with the rest of the engineering team, from design to release",
               "Keep the website widget small, fast and reliable on any customer's site",
               "Make every page responsive and accessible: keyboard, screen readers, contrast",
               "Improve page speed and Core Web Vitals on our website",
               "Write tests for your work and fix the bugs QA finds"],
        "need": ["3+ years building web front ends in production",
                 "Strong JavaScript, HTML and CSS, including without a framework",
                 "Layouts that work on phone browsers as well as desktop",
                 "Accessibility basics you apply without being asked",
                 "Good written English: we work remotely and write things down"],
        "nice": ["Built an embeddable widget or a script that runs on other people's websites",
                 "Worked with audio or real-time features in the browser",
                 "Designed screens yourself, or worked closely with a designer"],
        "question": "Show us something you built on the front end (a link if you can): what was hard about it, and what would you change?",
    },
    "devops-engineer": {
        "title": "DevOps Engineer (AWS, GCP, Azure)", "team": "engineering", "type": "Full-time", "openings": 1, "remote": True, "open": False, "filled": True,
        "posted": date(2026, 12, 11),
        "summary": "Keep Reyoz fast, secure and always on: deploys, monitoring, backups and the cloud setup behind a product that answers calls day and night.",
        "about": "Our AI receptionist answers real calls at any hour, so downtime means a business misses a customer. You own how "
                 "we run: how we deploy, how we watch it, how it copes when many calls come in at once, and how we recover when "
                 "something breaks. You'll work across AWS, Google Cloud and Azure.",
        "do": ["Run and improve our build and deploy pipeline, so every release is tested and easy to roll back",
               "Set up monitoring, logs and alerts that tell us about a problem before a customer does",
               "Manage cloud infrastructure as code",
               "Keep servers, secrets and access secure and up to date",
               "Own backups, and test that they restore",
               "Respond to incidents, and write up what happened and what we changed"],
        "need": ["3+ years in DevOps, site reliability or infrastructure work",
                 "Hands-on experience with AWS, Google Cloud (GCP) and Azure",
                 "Linux, Docker and networking: DNS, TLS, load balancers",
                 "Infrastructure as code (Terraform or similar) and CI/CD (GitHub Actions or similar)",
                 "Good written English: we work remotely and write things down"],
        "nice": ["An AWS, Google Cloud or Azure certification",
                 "Ran real-time or audio systems where a slow second matters",
                 "Kubernetes, and running databases: replication, backups and upgrades"],
        "question": "Tell us about an outage or incident you handled: what broke, how you found it, and what you changed afterwards.",
    },
    "software-qa": {
        "title": "Software QA Engineer", "team": "quality", "type": "Full-time", "openings": 1, "remote": True, "open": False, "closed": True,
        "summary": "Test every release of the dashboard, website chat and phone features before our customers see it.",
        "about": "Every change to Reyoz reaches business owners and their customers. You test it first: the owner's dashboard, "
                 "the chat and voice widget on websites, sign-up and billing, and calls to the AI receptionist. You write "
                 "clear bug reports, build automated checks, and tell us when a release isn't ready.",
        "do": ["Write test plans for new features and run them before each release",
               "Test on desktop and phone browsers (Chrome, Safari, Firefox) and on real phone calls",
               "Write automated end-to-end tests (Playwright or similar) and API checks",
               "Report bugs with exact steps, screenshots or recordings, and what you expected",
               "Re-test fixes and run regression checks on every release"],
        "need": ["2+ years in software QA for web applications",
                 "Experience writing automated tests (Playwright, Cypress, Selenium or Python test scripts)",
                 "Comfortable testing APIs (Postman or similar) and reading logs",
                 "Careful and curious: you find the bug in the case nobody thought of",
                 "Good written English"],
        "nice": ["Tested SaaS products, payments or subscription billing",
                 "Tested voice, chat or AI features"],
        "question": "Describe the best bug you've found: how you found it and why it mattered.",
    },
    "software-qa-nov-2026": {   # the first of the two QA posts: hired
        "title": "Software QA Engineer", "team": "quality", "type": "Full-time", "openings": 1, "remote": True,
        "open": False, "filled": True, "posted": date(2026, 11, 27),
        "summary": "Test every release of the dashboard, website chat and phone features before our customers see it.",
        "about": "Every change to Reyoz reaches business owners and their customers. You test it first: the owner's dashboard, "
                 "the chat and voice widget on websites, sign-up and billing, and calls to the AI receptionist. You write "
                 "clear bug reports, build automated checks, and tell us when a release isn't ready.",
        "do": ["Write test plans for new features and run them before each release",
               "Test on desktop and phone browsers (Chrome, Safari, Firefox) and on real phone calls",
               "Write automated end-to-end tests (Playwright or similar) and API checks",
               "Report bugs with exact steps, screenshots or recordings, and what you expected",
               "Re-test fixes and run regression checks on every release"],
        "need": ["8+ years in software QA for web applications",
                 "Experience writing automated tests (Playwright, Cypress, Selenium or Python test scripts)",
                 "Comfortable testing APIs (Postman or similar) and reading logs",
                 "Careful and curious: you find the bug in the case nobody thought of",
                 "Good written English"],
        "nice": ["Tested SaaS products, payments or subscription billing",
                 "Tested voice, chat or AI features"],
        "question": "Describe the best bug you've found: how you found it and why it mattered.",
    },
    "call-qa": {
        "title": "Call Quality Analyst", "team": "quality", "type": "Full-time", "openings": 3, "open": False, "filled": True,
        "summary": "Listen to our AI receptionist's calls and our team's sales calls, score them, and get every problem fixed.",
        "about": "Reyoz answers real phone calls for businesses, and our sales team makes calls every day. You listen. On "
                 "the AI receptionist's calls you check it understood the caller, got the name, number and address right, "
                 "booked correctly and sounded natural, and you flag problems to engineering with the exact moment in the "
                 "call. On our sales calls you check the script and the quality, and help coach the team.",
        "do": ["Review recorded calls every day and score them against our checklist",
               "Make test calls to our AI receptionist as different callers: accents, background noise, hard questions",
               "Report each problem with the call, the timestamp and what should have happened",
               "Review sales calls for script, tone and accuracy, and share feedback with the Sales Lead",
               "Track quality scores week by week and spot patterns"],
        "need": ["3+ years in call quality assurance, call center QA or customer support",
                 "Excellent listening skills and attention to detail",
                 "Strong English, including understanding US accents",
                 "Clear, short written reports"],
        "nice": ["Worked in a US-facing call center",
                 "Reviewed calls handled by a voice bot or IVR"],
        "question": "What do you listen for when you score a call? Give an example of a problem you caught.",
    },
    "business-developer": {
        "title": "Business Development Executive", "team": "growth", "type": "Full-time", "openings": 1, "open": False,   # to open soon
        "summary": "Build partnerships that bring us customers: roofing suppliers, marketing agencies, software companies and trade groups.",
        "about": "One partner can bring us dozens of customers. You find and sign partners who already work with roofers and "
                 "home-service businesses: marketing agencies that run their ads, roofing suppliers, CRM and job-management "
                 "software companies, and trade associations. You set up referral and reseller deals and help partners send "
                 "us their customers.",
        "do": ["Find and contact potential partners by LinkedIn, email and phone",
               "Pitch partnerships, agree referral or reseller terms, and sign them",
               "Give partners what they need to send us customers: a short pitch, a demo, a referral link",
               "Represent Reyoz in online communities and at industry events",
               "Track every partner and the customers they send"],
        "need": ["2+ years in business development, partnerships or B2B sales",
                 "Experience working with US companies",
                 "Excellent written and spoken English",
                 "Comfortable on LinkedIn and starting conversations with people you don't know"],
        "nice": ["Contacts in roofing, construction, home services or marketing agencies",
                 "Set up affiliate, referral or reseller programs before"],
        "question": "Tell us about a partnership or deal you brought in from nothing: who, how, and what came of it.",
    },
    "sales-intern": {
        "title": "Sales Intern", "team": "sales", "type": "Internship", "openings": 3, "posted": date(2026, 12, 11),
        "summary": "Learn B2B sales from the inside: research leads, make calls with our team, and help book demos with roofing companies.",
        "about": "A hands-on start in sales. You join our calling team and learn how we find roofing and home-service "
                 "businesses, talk to their owners and book demos. You start with research and listening in on calls, and "
                 "make your own calls once you're ready, with a team lead coaching you along the way.",
        "do": ["Research roofing and home-service businesses and find the owner's name and number",
               "Keep lead details in the CRM accurate and up to date",
               "Listen in on calls, then make your own calls with a team lead coaching you",
               "Send follow-up emails and help book demos for our closer",
               "Share what you hear from owners so we can improve the scripts"],
        "need": ["A student or recent graduate, or new to sales and keen to learn",
                 "Clear spoken and written English",
                 "Comfortable talking to people you don't know, and fine hearing no",
                 "Able to work US business hours (a night shift in Pakistan)",
                 "A computer, a reliable internet connection and a headset"],
        "nice": ["Studying business, marketing or communications",
                 "Any customer-facing experience: retail, a call center or a campus job"],
        "question": "Why sales, and why now? Tell us about a time you convinced someone of something.",
    },
    "hr": {
        "title": "HR Manager", "team": "people", "type": "Full-time", "openings": 1,
        "summary": "Own hiring and people at Reyoz: every role from job post to offer, onboarding, policies and a team people want to stay in.",
        "about": "We're hiring across sales, engineering and quality at the same time: most of the team works from our office "
                 "in Johar Town, Lahore, and our engineers work remotely. You "
                 "own hiring and everything after it: you run our hiring from job post to offer, make sure every applicant hears "
                 "back, set up onboarding, write the policies we need, and look after the people who join, so they do their best "
                 "work and stay.",
        "do": ["Run hiring end to end for every team: job posts, screening, interviews and offers",
               "Keep every candidate updated at each step, and candidate and employee records accurate and private",
               "Build a clear onboarding plan so each new hire is up and running in their first week",
               "Write and keep our people policies: time off, conduct, remote work, performance reviews",
               "Make sure we follow Pakistan's employment laws, with outside advisers where needed",
               "Set up regular one-to-ones, reviews and feedback across the team"],
        "need": ["4+ years in HR or recruiting",
                 "Experience hiring at volume for sales or call center roles, as well as specialist roles",
                 "Working knowledge of Pakistan's labour laws and employment practices",
                 "Experience with a team that's partly in the office and partly remote",
                 "Very organized, careful with private information, and clear, warm written and spoken English"],
        "nice": ["HR at a startup or a fast-growing small company",
                 "Used an applicant tracking system or an HR tool",
                 "A recognized HR certification (SHRM-CP or PHR)"],
        "question": "Tell us about a hiring process you built or fixed: what was wrong, what you changed, and what happened.",
    },
}
# roles merged or renamed: their old addresses go to the role that replaced them
MOVED = {"senior-hr": "hr", "junior-hr": "hr"}
ROLE_ORDER = ["sales-lead", "closer", "appointment-setter", "calling-agent", "sales-intern", "telephony-engineer",
              "full-stack-engineer", "frontend-developer", "devops-engineer", "software-qa", "software-qa-nov-2026",
              "call-qa", "business-developer", "hr"]


class ApplyError(ValueError):
    """Something wrong with what the applicant sent: shown to them beside the form."""


def open_roles():
    return [s for s in ROLE_ORDER if ROLES[s].get("open", True)]


def filled_roles():
    return [s for s in ROLE_ORDER if ROLES[s].get("filled")]


def closed_roles():
    return [s for s in ROLE_ORDER if ROLES[s].get("closed")]


def posted(r):
    return r.get("posted") or POSTED


def ensure_indexes():
    applications.create_index([("role", ASCENDING), ("email", ASCENDING)], unique=True)
    applications.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
    applications.create_index([("created_at", DESCENDING)])
    applications.create_index([("ip", ASCENDING), ("created_at", DESCENDING)])


# ---------- applying ----------

def _clean(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _text(v, n):
    """Free text: keeps line breaks, drops control characters."""
    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(v or "")).replace("\r\n", "\n").strip()
    return re.sub(r"\n{3,}", "\n\n", v)[:n]


def cv_kind(data: bytes, filename: str):
    """-> (content type, extension) for a real PDF, DOCX or DOC (by its first bytes, not its name), else None."""
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if data[:5] == b"%PDF-":
        return "application/pdf", "pdf"
    if data[:4] == b"PK\x03\x04" and ext == "docx":
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" and ext == "doc":
        return "application/msword", "doc"
    return None


def _safe_name(name, ext):
    base = re.sub(r"[^A-Za-z0-9._ -]+", "", (name or "").rsplit(".", 1)[0]).strip(" .")[:80] or "cv"
    return f"{base}.{ext}"


def validate(role, form):
    """The form's fields -> a clean dict, or ApplyError naming what to fix."""
    if role not in ROLES or not ROLES[role].get("open", True):
        raise ApplyError("This role isn't open any more.")
    f = {"name": _clean(form.get("name"), 100), "email": _clean(form.get("email"), 200).lower(),
         "phone": _clean(form.get("phone"), 40), "location": _clean(form.get("location"), 100),
         "linkedin": _clean(form.get("linkedin"), 300), "experience": _clean(form.get("experience"), 40),
         "start": _clean(form.get("start"), 40), "pay": _clean(form.get("pay"), 80),
         "answer": _text(form.get("answer"), 3000), "message": _text(form.get("message"), 3000)}
    if len(f["name"]) < 2:
        raise ApplyError("Please enter your full name.")
    if not EMAIL_RE.match(f["email"]):
        raise ApplyError("Please enter a valid email address.")
    if len(re.sub(r"\D", "", f["phone"])) < 7:
        raise ApplyError("Please enter a phone number we can call, with the country code.")
    if not f["location"]:
        raise ApplyError("Please tell us your city and country.")
    if f["experience"] not in EXPERIENCE:
        raise ApplyError("Please choose your years of experience.")
    if f["start"] not in START:
        raise ApplyError("Please tell us when you could start.")
    cur = _clean(form.get("pay_currency"), 10)
    if f["pay"]:
        if cur not in CURRENCIES:
            raise ApplyError("Please choose the currency of your expected pay.")
        if cur != "Other":
            f["pay"] = f"{cur} {f['pay']}"
    if len(f["answer"]) < 20:
        raise ApplyError("Please answer the question about your experience (a few sentences is plenty).")
    if f["linkedin"] and not re.match(r"^(https?://)?([a-z]{2,3}\.)?linkedin\.com/", f["linkedin"], re.I):
        raise ApplyError("The LinkedIn link should be your profile address, like linkedin.com/in/your-name.")
    if form.get("consent") not in ("1", "on", "yes", True):
        raise ApplyError("Please tick the box to let us keep your application.")
    return f


def too_many(ip):
    since = db.now() - timedelta(hours=1)
    return applications.count_documents({"ip": ip, "updated_at": {"$gte": since}}) >= PER_IP_HOUR


def apply(role, form, cv_bytes, cv_filename, ip=""):
    """Save an application (and its CV). The same email applying again for the same role updates the one it sent before.
    -> the application's id. Raises ApplyError."""
    f = validate(role, form)
    if not cv_bytes:
        raise ApplyError("Please attach your CV (PDF or Word).")
    if len(cv_bytes) > MAX_CV:
        raise ApplyError("Your CV is over 5 MB. Please send a smaller file (a PDF is usually best).")
    kind = cv_kind(cv_bytes, cv_filename)
    if not kind:
        raise ApplyError("Your CV must be a PDF or a Word document (.pdf, .docx or .doc).")
    if ip and too_many(ip):
        raise ApplyError("We've had several applications from your connection in the last hour. Please try again later.")
    now = db.now()
    old = applications.find_one({"role": role, "email": f["email"]}, {"_id": 1})
    aid = old["_id"] if old else db.new_id("app")
    ctype, ext = kind
    before = application_files.find_one({"_id": aid}, {"data": 0})
    doc = _store(aid, cv_bytes, ctype, ext)
    doc.update({"_id": aid, "name": _safe_name(cv_filename, ext), "type": ctype, "size": len(cv_bytes), "created_at": now})
    application_files.replace_one({"_id": aid}, doc, upsert=True)
    if before and before.get("key") and before.get("key") != doc.get("key"):
        _remove(before)                      # the CV this one replaces
    applications.update_one({"_id": aid}, {
        "$set": {**f, "role": role, "role_title": ROLES[role]["title"], "ip": ip, "updated_at": now,
                 "cv": {"name": _safe_name(cv_filename, ext), "type": ctype, "size": len(cv_bytes), "store": doc["store"]}},
        "$setOnInsert": {"status": "new", "notes": "", "created_at": now},
        "$inc": {"times_applied": 1}}, upsert=True)
    return aid


def move_merged_roles():
    """Applications sent to a role that has since been merged (MOVED) belong to the role that replaced it, so the admin
    finds them under it. role_title keeps what they applied for. Run when the app starts. -> how many moved."""
    n = 0
    for old, new in MOVED.items():
        n += applications.update_many({"role": old}, {"$set": {"role": new, "applied_as": old}}).modified_count
    return n


# ---------- the platform admin's list ----------

def public(a):
    """An application for the admin screen (without the IP address)."""
    a = dict(a)
    a["id"] = a.pop("_id")
    a.pop("ip", None)
    for k in ("created_at", "updated_at"):
        if a.get(k):
            a[k] = a[k].isoformat()
    return a


def _filter(role=None, status=None, q=None):
    f = {}
    if role:
        f["role"] = role
    if status:
        f["status"] = status
    if q:
        rx = {"$regex": re.escape(q.strip()[:100]), "$options": "i"}
        f["$or"] = [{"name": rx}, {"email": rx}, {"phone": rx}, {"location": rx}]
    return f


def search(role=None, status=None, q=None, page=1, per=50):
    f = _filter(role, status, q)
    total = applications.count_documents(f)
    page = max(1, int(page or 1))
    rows = applications.find(f).sort("created_at", -1).skip((page - 1) * per).limit(per)
    return {"applications": [public(a) for a in rows], "total": total, "page": page, "per": per,
            "pages": max(1, -(-total // per))}


def summary():
    """Counts for the tabs and the role filter: {statuses: {status: n}, roles: [{slug, title, open, total, new}]}."""
    by_status = {s: 0 for s in STATUSES}
    for r in applications.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}]):
        by_status[r["_id"]] = r["n"]
    by_role = {r["_id"]: r for r in applications.aggregate([{"$group": {
        "_id": "$role", "total": {"$sum": 1}, "new": {"$sum": {"$cond": [{"$eq": ["$status", "new"]}, 1, 0]}}}}])}
    roles = [{"slug": s, "title": ROLES[s]["title"], "open": ROLES[s].get("open", True), "openings": ROLES[s].get("openings"),
              "total": by_role.get(s, {}).get("total", 0), "new": by_role.get(s, {}).get("new", 0)} for s in ROLE_ORDER]
    return {"statuses": by_status, "total": sum(by_status.values()), "roles": roles,
            "status_labels": STATUS_LABEL}


def update(aid, status=None, notes=None):
    s = {"updated_at": db.now()}
    if status is not None:
        if status not in STATUSES:
            raise ApplyError("Unknown status")
        s["status"] = status
    if notes is not None:
        s["notes"] = _text(notes, 5000)
    r = applications.find_one_and_update({"_id": aid}, {"$set": s}, return_document=True)
    return public(r) if r else None


def delete(aid):
    f = application_files.find_one({"_id": aid}, {"data": 0})
    if f:
        _remove(f)
    application_files.delete_one({"_id": aid})
    return applications.delete_one({"_id": aid}).deleted_count == 1


def cv(aid):
    """-> {name, type, data} for the admin's download, wherever the CV is kept, or None."""
    f = application_files.find_one({"_id": aid})
    if not f:
        return None
    if f.get("data") is not None:
        return {"name": f["name"], "type": f["type"], "data": bytes(f["data"])}
    data = object_storage.get(f["key"], f["store"], object_storage.target_for(f["store"], f.get("bucket")))
    return {"name": f["name"], "type": f["type"], "data": data}


# ---------- where CVs are kept ----------

def _store(aid, data, ctype, ext):
    """Upload the CV privately to the bucket. -> the file's place: {store, bucket, key}, or {store: "db", data} when
    there's no bucket or the upload failed (the application is never lost; move_cvs_to_storage tries again)."""
    provider, s = object_storage.private_target()
    if provider:
        key = f"private/careers/{aid}/{secrets.token_urlsafe(32)}.{ext}"
        try:
            object_storage.put_private(key, data, ctype, provider, s)
            return {"store": provider, "bucket": s["bucket"], "key": key}
        except Exception:   # noqa: BLE001 - keep the CV in the database instead
            log.exception("CV upload to %s failed; kept in the database for now", provider)
    return {"store": "db", "data": Binary(data)}


def _remove(f):
    if f.get("key") and f.get("store") not in (None, "db"):
        try:
            object_storage.delete(f["key"], f["store"], object_storage.target_for(f["store"], f.get("bucket")))
        except Exception:   # noqa: BLE001 - a leftover file in the bucket isn't worth failing the request for
            log.exception("Couldn't delete CV %s from %s", f["key"], f["store"])


def move_cvs_to_storage(limit=500):
    """CVs kept in the database (no bucket at the time, or a failed upload) -> the bucket, once one works.
    -> how many were moved."""
    provider, _ = object_storage.private_target()
    if not provider:
        return 0
    moved = 0
    for f in application_files.find({"data": {"$ne": None}}).limit(limit):
        ext = f["name"].rsplit(".", 1)[-1] if "." in f["name"] else "pdf"
        doc = _store(f["_id"], bytes(f["data"]), f["type"], ext)
        if doc["store"] == "db":
            break                            # the bucket isn't taking files right now: try again next start
        application_files.update_one({"_id": f["_id"]}, {"$set": doc, "$unset": {"data": ""}})
        applications.update_one({"_id": f["_id"]}, {"$set": {"cv.store": doc["store"]}})
        moved += 1
    return moved


def export_rows(role=None, status=None, q=None):
    cols = ["created_at", "role_title", "status", "name", "email", "phone", "location", "linkedin", "experience", "start",
            "pay", "answer", "message", "notes"]
    rows = [cols]
    for a in applications.find(_filter(role, status, q)).sort("created_at", -1):
        rows.append([a["created_at"].strftime("%Y-%m-%d %H:%M") if a.get("created_at") else ""] +
                    [str(a.get(c) or "") for c in cols[1:]])
    return rows
