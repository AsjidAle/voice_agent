"""Structured landing page copy and showcase data."""
from app.services import demo
from app.utils import config

FEATURES = [
    ("chat", "Answers the usual questions", "Prices, areas, guarantees, opening hours. All from details you've signed off."),
    ("lead", "Gets the details you need", "Name, number, ZIP code and what they need, so you can call back ready to help."),
    ("cal", "Books appointments", "Offers the free slots in your calendar and books the visit, inspection or appointment the customer picks."),
    ("alert", "Spots an emergency", "Something urgent at midnight, like a roof leak, gets calm safety advice and is flagged to you at once, or put through to your on-call phone when a phone number is connected."),
    ("palette", "Looks like your business", "Your colors, your logo and your name on the chat. You pick the voice it speaks in too."),
    ("shield", "Sticks to what you've approved", "Prices, guarantees and promises only come from details you've approved. If it isn't sure, it says so and takes a message instead."),
]


WORKS_WITH = ["WordPress", "Wix", "Squarespace", "Shopify", "Webflow", "Google Tag Manager"]


FAQ = [
    (
        f"What is {config.BRAND_NAME}?",
        config.BRAND_DEFINITION
        + " It was built first for roofers, who can't answer the phone from a roof, and it also "
        "works for plumbers, electricians, HVAC companies, dental practices and salons in the US and UK.",
    ),
    (
        "Will it make up prices or promises?",
        "It's built not to. Prices, guarantees and promises only ever come from your approved answers and business profile, and it "
        "won't agree discounts or take on work you don't do. If it doesn't know, it says so and offers to have your team call back, and "
        "the question lands in your dashboard so you can add the answer once. Like any assistant it can sometimes misread a question, "
        "so every conversation is there for you to check.",
    ),
    (
        "How long does it take to set up?",
        "About ten minutes. Paste your website, check the business profile and starter answers it writes, then add one line of code "
        "to your site (or send it to whoever looks after your website).",
    ),
    (
        "Does it work with my website?",
        "Yes. It works on WordPress, Wix, Squarespace, Shopify and any site where you can add a script tag. Your colors and logo are "
        "picked up automatically, and it looks right on phones.",
    ),
    (
        "Can customers talk to a real person?",
        "Yes, whenever they ask. You see it right away in your dashboard and can take over the chat yourself. With a phone number "
        "connected, calls are put through to your phone using your own forwarding rules; otherwise it takes a message and you call them back.",
    ),
    (
        "What happens with emergencies at night?",
        "It recognizes what counts as urgent in your line of work, like a leak or storm damage for a roofer, gives simple safety advice, takes the details and marks it urgent. You get an "
        "instant email, and with a phone number connected the call is put straight through to your on-call phone.",
    ),
    (
        "Who can see our customers' conversations?",
        "Only your team. The AI runs on our own servers, so conversations aren't sent to outside AI companies, and we never use one "
        "business's conversations to answer another's customers.",
    ),
    (
        "Is there a contract?",
        "No. Set up your assistant and test it on your own business for free. When you're happy, choose a plan to put it live: "
        "your first month is 30% off. After that you pay monthly or yearly and can cancel any time from your dashboard.",
    ),
]


CASES = [
    dict(
        dot="red",
        tag="Emergency",
        cap=("A leak at 11:42 pm.", "Calmed, checked, and put through to your on-call roofer (with a phone number connected)."),
        channel="Call",
        when="11:42 pm",
        quote="Water's coming through the bedroom ceiling.",
        msgs=[
            ("c", "Water's coming through the bedroom ceiling."),
            ("a", "I'm sorry, that sounds stressful. Keep away from any wet outlets or wiring and put a bucket under the drip. What's your ZIP code?"),
            ("c", "80211."),
            ("a", "Thanks. I'm putting you through to our on-call roofer now."),
        ],
        steps=[
            (0, "alert", "Recognized an emergency", "Water coming in · marked urgent"),
            (1, "shield", "Safety advice given", "From your approved wording"),
            (2, "globe", "80211 is in your area", "Denver · covered"),
            (3, "phone", "Calling your on-call phone", "Connected"),
        ],
        out=("red", "Put through to on-call", "11:42 pm"),
    ),
    dict(
        dot="blue",
        tag="Quote",
        cap=("A price question at lunchtime.", "Answered from your price list, then turned into a quote request."),
        channel="Chat",
        when="2:15 pm",
        quote="How much to replace my gutters?",
        msgs=[
            ("c", "How much to replace my gutters?"),
            ("a", "As a guide, new gutters on a typical single-story home are $1,000 to $2,000. The final price is confirmed after a free visit."),
            ("c", "Can someone come and quote?"),
            ("a", "Of course. Can I take your name and the ZIP code of the property?"),
        ],
        steps=[
            (1, "book", "Matched your price list", "Gutter replacement · $1,000–$2,000"),
            (3, "lead", "Started a quote request", "Taking name, ZIP code and job"),
            (3, "chat", "Lead emailed to you", "As soon as the details are in"),
        ],
        out=("blue", "Lead sent to you", "Gutter replacement"),
    ),
    dict(
        dot="green",
        tag="Booking",
        cap=("Someone wants a roofer next week.", "Booked into a free slot in your calendar while they're still on the page."),
        channel="Chat",
        when="9:08 am",
        quote="Can someone look at my roof next week?",
        msgs=[
            ("c", "Can someone look at my roof next week?"),
            ("a", "I can book a free inspection. Which suits you?", ["Tue 9:00", "Tue 2:00", "Thu 11:00"]),
            ("c", "Tuesday at 2."),
            ("a", "You're booked in for Tuesday at 2pm. The team will see you then."),
        ],
        steps=[
            (1, "cal", "Checked your calendar", "3 free slots next week"),
            (3, "check", "Booked Tue 2:00 pm", "Added to your calendar"),
            (3, "chat", "Booking emailed to you", "With the customer's details"),
        ],
        out=("green", "Booked", "Tue 2:00 pm · in your calendar"),
    ),
    dict(
        dot="amber",
        tag="After hours",
        cap=("Sunday night. Office closed.", "Answered anyway, and the lead is waiting for you on Monday morning."),
        channel="Chat",
        when="Sun 10:14 pm",
        quote="Are you open on Saturdays?",
        msgs=[
            ("c", "Are you open on Saturdays?"),
            ("a", "Yes, Saturday 9am to 12pm. We're closed right now, but I can take your details and the team will call you first thing."),
            ("c", "Yes please, it's about my chimney."),
            ("a", "No problem. Can I take your name?"),
        ],
        steps=[
            (1, "clock", "Answered from your hours", "Sat 9am–12pm"),
            (1, "moon", "Office closed right now", "Offered a call back"),
            (3, "lead", "Lead saved for the morning", "Chimney · call back Monday"),
        ],
        out=("amber", "Lead taken out of hours", "Called back Monday"),
    ),
    dict(
        dot="blue",
        tag="Not sure",
        cap=("A question you haven't answered yet.", "No guessing. It takes a message and asks you once."),
        channel="Chat",
        when="4:30 pm",
        quote="Do you fit solar panels?",
        msgs=[
            ("c", "Do you fit solar panels?"),
            ("a", "That's not something I can answer, but I can get the team to call you back about it."),
            ("c", "Sure, that's fine."),
        ],
        steps=[
            (1, "book", "No approved answer found", "Solar panels"),
            (1, "shield", "Didn't guess", "Offered a call back instead"),
            (2, "lead", "Passed to your team", "They call back about it"),
        ],
        out=("violet", "Message taken", "Your team calls back"),
    ),
    dict(
        dot="green",
        tag="A person",
        cap=("They want to talk to a human.", "Your team is alerted and takes over the conversation."),
        channel="Chat",
        when="11:20 am",
        quote="Can I speak to someone?",
        msgs=[
            ("c", "Can I speak to someone?"),
            ("a", "Of course. I've let the team know and someone will pick this up in a moment."),
            ("s", f"Sam from {demo.SAMPLE_SHORT} joined the chat"),
            ("p", "Hi, it's Sam. How can I help?"),
        ],
        steps=[
            (0, "users", "Asked for a person", "Handover requested"),
            (1, "alert", "Your team was alerted", "Live in your dashboard"),
            (2, "check", "Sam took over the chat", "The assistant steps back"),
        ],
        out=("green", "Handed over to Sam", ""),
    ),
]


AUDIENCE_LD = {"@type": "BusinessAudience", "audienceType": "Roofing companies and home service businesses"}
