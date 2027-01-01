"""Layer: Pricing. How much a job costs, from the business's price book (app/pricing.py) and price facts, and a
price or budget outside its range. Asked at any point; part-way through taking details it's answered and the
details carry on (Wrap-up).

Steps, in run() order: price_outside, price_book_reply, our_plans. Price facts are answered by the Questions layer's
fact step through price_fact here. our_plans is for one business only: our own receptionist on our own website
(config.SITE_AGENT_KEY), asked what the plans cost.
"""
import re

from app.utils import config
from app.services import pricing
from app.models.industry import roofing_guttering as pack
from app.services.brain import bank, forwarding, understand
from app.services.brain.layers.common import _AMOUNT, _INCLUDES, _no_spoken_at, _service_in

# "how much to repoint my chimney?", "what do you charge per square metre?": a price for a job (the price book)
_PRICE_ASK = re.compile(r"\b(how much|what (would|will|does|do|is) (it|you|that|this|the job) (cost|charge|be)|what do you charge|"
                        r"(the |your |a )?(cost|price|prices|pricing|charge|charges|rates?) (of|for|to|on)|ballpark|rough (price|cost|idea)|"
                        r"price (list|guide)|per (square|hour|day|met(re|er)|f(oo|ee)t|linear))\b", re.I)

# ...but not the price of the quote itself, payment, finance or the call-out fee (other answers cover those)
_PRICE_NOT = re.compile(r"\b(free (quote|estimate|inspection|survey)s?|call[- ]?out|deposit|finance|instal?ments?|vat\b|"
                        r"pay(ment)? (by|with|in|plan|options?|methods?)|by card|in cash|discounts?|"
                        r"(a|the|your|for) (free )?(quote|estimate|quotes|estimates)\b)", re.I)
# how they'd pay, not how much: "do you take cash?", "can I pay by card?", "is a bank transfer ok?"
_PAY_METHOD = (r"(cash|cards?|credit cards?|debit cards?|bank transfers?|bacs|cheques?|paypal|apple pay|google pay|contactless|amex|"
               r"american express|visa|mastercard|venmo|zelle|direct debit)")
_PAY_HOW = re.compile(rf"\b(pay|paying|paid|payment|payments)\b.{{0,30}}\b({_PAY_METHOD}|checks?)\b|"
                      rf"\b{_PAY_METHOD}\b.{{0,30}}\b(pay|paying|payment|payments|accepted|ok|okay|fine)\b|"
                      rf"\b(accept|take|taking)\s+(a |any |my |personal )?({_PAY_METHOD}|checks?)\b|"
                      r"\b(how|ways?) (can|do|could|should|to) (i|we) pay\b|\bpayment (methods?|options?|types?)\b|"
                      r"\bmethods? of payment\b", re.I)
# spreading the cost: "can I pay in instalments?", "do you do payment plans?", "is there finance?"
_PAY_SPREAD = re.compile(r"\b(instal?ments?|monthly (payments?|instal?ments?)|pay(ing)? monthly|payment plans?|financ(e|ing)|"
                         r"spread (the )?(cost|payments?)|pay(ing)? (it )?(off|in stages|in parts|over time|later|bit by bit)|"
                         r"on credit|credit (terms|agreement)|interest[- ]free|klarna|clearpay|buy now,? pay later)\b", re.I)
# the quote itself: when it comes, how it's sent, whether someone has to visit first
_QUOTE_WORD = re.compile(r"\b(quotes?|quotations?|estimates?)\b", re.I)
_QUOTE_HOW = re.compile(r"\b(how long|how soon|how quick\w*|when (will|would|do|can|should)|takes?|receive|get it|come through|"
                        r"send|sent|e-?mail\w*|post(ed)?|in writing|written|on paper|how do(es)?|works?|process|need to (visit|come|see)|"
                        r"visit first|have to (visit|come)|over the phone|by phone|from (photos?|pictures?)|without (a )?visit(ing)?)\b", re.I)


def own_answer_key(text):
    """How they'd pay, spreading the cost, or how a quote works -> the business's own answer for it ("payment",
    "finance", "quote_process": the industry pack's template keys), else None. The Questions layer gives that answer
    when no approved answer sits closer (questions.understand_intent): never the price of a job or the deposit."""
    t = text or ""
    if len(t) > 160:
        return None
    if _PAY_SPREAD.search(t):
        return "finance"
    if _PAY_HOW.search(t):
        return "payment"
    if _QUOTE_WORD.search(t) and _QUOTE_HOW.search(t) and not _PRICE_ASK.search(t) \
            and not re.search(r"\b(valid\w*|expir\w*|honou?r\w*|stands?|good for|lasts?|binding|chang\w*|go up)\b", t, re.I):
        return "quote_process"                          # not "how long is the quote valid?": that isn't in how it works
    return None


_GERUND = {"replace": "replacing", "fix": "fixing", "repair": "repairing", "clean": "cleaning", "fit": "fitting",
           "install": "installing", "remove": "removing", "reseal": "resealing", "repoint": "repointing", "renew": "renewing",
           "paint": "painting", "clear": "clearing", "supply": "supplying", "rebuild": "rebuilding", "re-roof": "re-roofing",
           "reroof": "re-roofing", "unblock": "unblocking", "treat": "treating", "seal": "sealing", "inspect": "inspecting",
           "survey": "surveying", "lay": "laying", "build": "building", "strip": "stripping", "felt": "felting"}


# Our own receptionist, asked about our plans: "how much is it?", "what's in Pro?", "do you have a yearly price?"
_PLAN_ASK = re.compile(r"\b(how much|pric(e|es|ed|ing)|costs?|charges?|fees?|(?<!success )(?<!conversion )(?<!response )(?<!answer )rates?|"
                       r"plans?|packages?|subscriptions?|tiers?|"
                       r"(per|a|each) (month|year)|monthly|yearly|annual(ly)?|expensive|cheap(er|est)?|afford(able)?)\b", re.I)
# the same, without the bare word "plan" ("is there a free plan?" asks about free, not what a plan costs)
_PLAN_ASK_PRICE = re.compile(r"\b(how much|pric(e|es|ed|ing)|costs?|charges?|fees?|(?<!success )(?<!conversion )(?<!response )(?<!answer )rates?|"
                             r"expensive|cheap(er|est)?)\b", re.I)
# what a named plan has, or two plans compared: "what do I get with Pro?", "Starter vs Business", "the difference between…"
_PLAN_ABOUT = re.compile(r"\b(differen\w+|vs\.?|versus|compar\w+|what do (i|we|you) get|what'?s (in|included|on)|included?|includes|"
                         r"features?|which (one|plan|is)|better|best|right for|suit\w*|should i|recommend\w*|what (is|does)|tell me about|"
                         r"more about|limits?|how many)\b", re.I)
# trying it without paying, and leaving: both in the approved answer to "Is there a contract?"
_FREE_OR_CANCEL = re.compile(r"\b(free trial|trial( period)?|try (it|this|you|that)( out)?|test (it|this)( out)?|(is|are) (it|this|you|that) "
                             r"free|free (plan|version|tier|account|option)|free to (use|try|start|set ?up)|for free|cancel\w*|"
                             r"contracts?|commit\w*|tied in|lock(ed)?[- ]in|minimum (term|period)|notice period)\b", re.I)
_PLAN_YEARLY = re.compile(r"\b(year(ly)?|annual(ly)?|per year|a year|12 months)\b", re.I)
_PLAN_WORD = r"\s+(plan|tier|package|option|subscription|version|one)\b"
# plan names that are also everyday words ("for my business"): only a plan when the word "plan" follows
_PLAN_COMMON = {"business", "basic", "standard", "team", "free", "plus", "growth", "premium", "starter"}
_MONEY = {"gbp": "£", "usd": "$", "eur": "€"}


def _money(cents, currency):
    sym = _MONEY.get((currency or "usd").lower(), "")
    return f"{sym}{cents / 100:,.0f}" if cents % 100 == 0 else f"{sym}{cents / 100:,.2f}"


def _num(n, k):
    v = float(n.replace(",", ""))
    return v * 1000 if k else v


def _amount_in(text):
    m = _AMOUNT.search(text or "")
    if not m:
        return None
    g = m.groups()
    for n, k in ((g[0], g[1]), (g[2], g[3]), (g[4], g[5])):
        if n:
            return _num(n, k)
    return None


def price_bounds(text):
    """"£80 to £150 for a semi" -> (80, 150); "from £1,200" -> (1200, None); "up to $500" -> (None, 500)."""
    nums = [_num(n, k) for n, k in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s?(k\b)?", str(text or ""), re.I)]
    if not nums:
        return None, None
    if re.match(r"\s*up to", str(text), re.I):
        return None, nums[0]
    if len(nums) == 1:
        return (nums[0], None) if re.match(r"\s*from", str(text), re.I) else (nums[0], nums[0])
    return min(nums[:2]), max(nums[:2])


# how much of it a plan allows: "is there a limit on chats?", "how many users can I have?", "we get 500 calls a day"
_PLAN_LIMITS = re.compile(
    r"\b(limit(s|ed)?|caps?|capped|allowances?|quota|unlimited|fair use|run out|go over|exceed\w*|overage)\b|"
    r"\bhow many (chats?|messages?|conversations?|calls?|minutes?|users?|seats?|logins?|staff|team members?|people|visitors?|"
    r"enquir\w+|leads?)\b|\b\d[\d,]*k? (calls?|chats?|messages?|conversations?|enquir\w+|visitors?|customers?) (a|per|each|every) "
    r"(day|week|month|hour)\b|\b(high|large|big|heavy) (volume|traffic)\b|\bhandle (that|this|the) (volume|many|much)\b", re.I)
_PLAN_SEATS = re.compile(r"\b(users?|seats?|logins?|staff|team members?|colleagues?|employees?|people)\b(?!.{0,20}\b(call|chat|message|visit))", re.I)


class PricingLayer:
    """Pricing: the steps and handlers of this layer (mixed into respond._Turn)."""

    def price_fact(self):
        r = self.price_book_reply(force=True)
        if r:
            return r
        svc = _service_in(self.text)
        ranges = self.fields.get("price_ranges") or {}
        offer = self.fill(" Would you like a {v_quote}?")
        if svc:
            self.state["price_svc"] = svc
        if svc and ranges.get(svc):
            entry = next(e for e in pack.PACK if e["template_key"] == f"price_{svc}")
            text = pack.fill_template(entry["answer"], self.fields, self.region)
            if text:
                self.state["offer"] = "quote"
                return self.fact_reply(text, [f"price_ranges.{svc}"])
        generic = {"gutter_cleaning": "price_generic_gutter_cleaning", "reroof": "price_generic_reroof",
                   "roof_repair": "price_generic_repair"}.get(svc, "price_generic")
        entry = next(e for e in pack.PACK if e["template_key"] == generic)
        self.state["offer"] = "quote"
        text = self.fill(entry["answer"])
        return self.fact_reply(text if text.endswith("?") else text + offer, [])

    def our_plan_list(self):
        """-> [the plans with a price, cheapest first] in the visitor's currency, from the live list; [] when unread."""
        from app.services import own_site
        from app.utils import site_snapshot
        try:
            plans, _labels = site_snapshot.plans_for(own_site.named_currency(self.text)
                                                     or ("gbp" if self.conv.get("country") == "GB" else "usd"))
        except Exception:      # noqa: BLE001 - no price list to read: the usual handling
            return []
        paid = [p for p in plans if not p.get("contact_sales") and (p.get("price") or {}).get("month")]
        return sorted(paid, key=lambda p: p["price"]["month"])

    def plan_fit(self, kind, feature, label):
        """"Which plan has live calls?", "does Starter include booking?", "which plan do I need?": answered from what
        the live plans include, so it stays right when a plan changes. -> reply, or None (no list to read)."""
        paid = self.our_plan_list()
        if not paid:
            return None
        has = lambda p, f: f in (p.get("features") or [])                                   # noqa: E731
        at = lambda p: f"{p['name']} at {_money(p['price']['month'], p.get('currency'))} a month"   # noqa: E731
        self.state["fallbacks"] = 0
        if kind == "feature":
            those = [p for p in paid if has(p, feature)]
            named = [p for p in paid if re.search(rf"\b{re.escape(p['name'])}\b", self.text, re.I)]
            if not those:
                return self.fact_reply(f"Our standard plans don't include {label}. The team can tell you what's possible.", ["plans"])
            if len(those) == len(paid):
                return self.fact_reply(f"{'Yes, every' if named else 'Every'} plan includes {label}, from {at(paid[0])}.", ["plans"])
            first = those[0]
            if len(named) == 1:
                yes = named[0] in those
                if yes:
                    return self.fact_reply(f"Yes, {named[0]['name']} includes {label}.", ["plans"])
                return self.fact_reply(f"No, {named[0]['name']} doesn't include {label}. That comes with {at(first)}.", ["plans"])
            return self.fact_reply(f"You get {label} with {at(first)}.", ["plans"])
        live = next((p for p in paid if has(p, "live_calls")), None)
        if not live or live is paid[0]:
            return None
        return self.fact_reply(f"If you want visitors put through to your phone while they're on your site, or a phone number the "
                               f"assistant answers, you need {at(live)}. If chat, taking details and bookings are enough, "
                               f"{at(paid[0])} does that. If you're paying for ads, I'd start with {live['name']}, because speaking to "
                               "people while they're on the page is the point. You can move between plans at any time.", ["plans"])

    def our_plans(self):
        """Our own receptionist on our own website: what the plans cost, from the live price list (the one the pricing
        section of the page shows, in the visitor's currency), never from memory or the AI. An approved answer that
        fits the question has already been given by now (bank_answer comes first)."""
        key = config.SITE_AGENT_KEY
        t = _no_spoken_at(self.text)                   # an email address read out isn't a question about our rates
        if not key or self.tenant.get("public_key") != key or len(t) > 240:
            return None
        if _FREE_OR_CANCEL.search(t) and not _PLAN_ASK_PRICE.search(t):
            # "can I try it first?", "can I cancel any time?": our own answers
            from app.services import own_site
            find = lambda k: next((e for e in bank._index.get(self.tenant["_id"])[0]                 # noqa: E731
                                   if e.get("template_key") == own_site.PREFIX + k), None)
            entry = None if re.search(r"\bcancel|contract|commit|tied|lock|minimum|notice", t, re.I) else \
                find("free_trial") or find(own_site.INSTEAD["free_trial"])
            if entry:
                return self.bank_reply(entry, 1.0)
            entry = next((e for e in bank._index.get(self.tenant["_id"])[0]
                          if any(re.search(r"\bcontract\b", q, re.I) for q in e.get("questions") or [])), None)
            if entry:
                r = self.bank_reply(entry, 1.0)
                if not re.search(r"\b(contracts?|commit\w*|tied in|lock(ed)?[- ]in|minimum (term|period)|notice period)\b", t, re.I):
                    # the answer opens with the "No." to its own question: not the answer to "can I cancel any time?"
                    rest = re.sub(r"^\s*(no|yes)[.!,]\s+", "", r["text"], flags=re.I)
                    r["text"] = rest[:1].upper() + rest[1:]
                return r
        from app.utils import site_snapshot
        try:
            from app.services import own_site
            # in the currency they name ("what's that in pounds?"), else pounds for a visitor in the UK, dollars elsewhere
            plans, labels = site_snapshot.plans_for(own_site.named_currency(t) or ("gbp" if self.conv.get("country") == "GB" else "usd"))
        except Exception:      # noqa: BLE001 - no price list to read: the usual handling
            return None
        paid = [p for p in plans if not p.get("contact_sales") and (p.get("price") or {}).get("month")]
        if not paid:
            return None
        yearly = bool(_PLAN_YEARLY.search(t))

        def price(p):
            cur = p.get("currency")
            if yearly and p["price"].get("year"):
                return f"{_money(p['price']['year'], cur)} a year"
            return f"{_money(p['price']['month'], cur)} a month"

        def named(p):
            m = re.search(rf"\b{re.escape(p['name'])}\b({_PLAN_WORD})?", t, re.I)
            return bool(m) and (bool(m.group(1)) or p["name"].lower() not in _PLAN_COMMON
                                or bool(re.search(rf"\b(the|your|on|for)\s+{re.escape(p['name'])}\b(?!\s+(i|we|my|our)\b)", t, re.I)
                                        and p["name"].lower() != "business"))
        asked = [p for p in plans if named(p)]
        mentioned = [p for p in plans if re.search(rf"\b{re.escape(p['name'])}\b", t, re.I)]
        if len(mentioned) >= 2:                        # "starter vs business", "the difference between Starter and Pro"
            asked = mentioned
        if _PLAN_LIMITS.search(t) and not self.state.get("flow"):
            # "is there a limit on chats?", "we get 500 calls a day, can it handle that?": each plan's allowance
            lim = lambda p: p.get("limits") or {}                                           # noqa: E731
            if _PLAN_SEATS.search(t):
                parts = [f"{p['name']} has {lim(p)['seats']} user" + ("s" if lim(p)["seats"] != 1 else "") for p in paid if lim(p).get("seats")]
            else:
                parts = []
                for p in paid:
                    has = [f"{lim(p)[k]:,} {w}" for k, w in (("messages_per_month", "messages"), ("call_minutes_per_month", "call minutes"))
                           if lim(p).get(k)]
                    if has:
                        parts.append(f"{p['name']} includes {' and '.join(has)} a month")
            if parts:
                self.state["fallbacks"], self.state["offer"] = 0, "quote"
                text = (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + "."
                return self.fact_reply(f"Each plan has a monthly allowance: {text} If you need more, you can move up a plan at any "
                                       "time, and for big volumes the team can work out a plan with you. Would you like someone to "
                                       "contact you about it?", ["plans"])
        if not _PLAN_ASK.search(t) and not (len(mentioned) >= 2 or (asked and _PLAN_ABOUT.search(t))):
            return None
        self.state["fallbacks"] = 0
        if len(asked) == 1 and asked[0].get("contact_sales"):
            self.state["offer"] = "quote"
            return self.fact_reply(f"{asked[0]['name']} is priced around your branches and volume, so the team works out a "
                                   "price with you. Would you like someone to contact you about it?", ["plans"])
        asked = [p for p in asked if not p.get("contact_sales")]

        def includes(p, most=None):
            lim, has = p.get("limits") or {}, []
            if lim.get("messages_per_month"):
                has.append(f"{lim['messages_per_month']:,} messages a month")
            if lim.get("call_minutes_per_month"):
                has.append(f"{lim['call_minutes_per_month']:,} call minutes a month")
            if lim.get("seats"):
                has.append(f"{lim['seats']} user" + ("s" if lim["seats"] != 1 else ""))
            has += [(labels.get(f) or f)[:1].lower() + (labels.get(f) or f)[1:] for f in p.get("features") or []]
            return has[:most] if most else has
        if len(asked) == 1:
            p = asked[0]
            has = includes(p)
            other = p["price"].get("month" if yearly else "year")
            both = f", or {_money(other, p.get('currency'))} a {'month' if yearly else 'year'}" if other else ""
            text = f"{p['name']} is {price(p)}{both}."
            if has:
                text += f" It includes {pack.join_list(has)}."
            return self.fact_reply(text, ["plans"])
        if len(asked) == 2 and _PLAN_ABOUT.search(t):   # two plans side by side: the price and what each one has
            text = " ".join(f"{p['name']} is {price(p)}" + (f", with {pack.join_list(includes(p, 5))}." if includes(p) else ".")
                            for p in asked)
            return self.fact_reply(text, ["plans"])
        show = asked if len(asked) > 1 else paid
        parts = [f"{p['name']} is {price(p)}" + (f" ({p['tagline'][:1].lower() + p['tagline'][1:]})" if p.get("tagline") else "")
                 for p in show]
        text = pack.join_list(parts) + "."
        if not any("testing is free" in (m.get("text") or "") for m in self.conv.get("messages") or []):
            text += " Setting up and testing is free: you pay when you put it live."
        return self.fact_reply(text, ["plans"])

    def price_job(self, line):
        """How to say what a price line is for: "replacing slipped tiles", "chimney repointing", "a new roof"."""
        if str(line.get("id", "")).startswith("r_") and line.get("service") in pack.SERVICES:
            return pack._say(line["service"])                 # an older one-per-service range: the service's own words
        job = (line.get("job") or "").strip()
        first, _, rest = job.partition(" ")
        verb = _GERUND.get(first.lower())
        if verb:
            return f"{verb} {rest}".strip().lower() if not any(w.isupper() and len(w) > 1 for w in rest.split()) else f"{verb} {rest}".strip()
        low = job[:1].lower() + job[1:] if not job[:2].isupper() else job
        return ("a " + low) if first.lower() == "new" and not low.endswith("s") else low

    def price_book_reply(self, force=False):
        """A price for a specific job, from the business's price book (app/pricing.py). The words come from the
        owner's line, never from the AI. A line is never stretched to fit: a per-job price isn't given as a price per
        square metre, and a price for a semi isn't given as the price for a bungalow. Nothing in the book for the job
        asked about: no figure, an offer of a quote, and the question is logged so the owner can add a price."""
        t = self.text
        if (not force and not _PRICE_ASK.search(t)) or _PRICE_NOT.search(t) or _INCLUDES.search(t) or understand.other_trade(t):
            return None
        book, svc = pricing.lines(self.fields), _service_in(t)
        line, score = pricing.find(self.tenant["_id"], book, t, self.vec, service=svc) if book else (None, 0.0)
        offer = " " + self.fill("Would you like me to arrange a {v_quote}?")
        if svc:
            self.state["price_svc"] = svc
        if line is None:
            offered = self.fields.get("services_offered") or []
            if not svc and score < pricing.MAYBE and not pricing.TRADE.search(t):
                return None                                 # not clearly a job this business does: the usual handling
            if svc and offered and svc not in offered:
                return None                                 # a service they don't offer: answered as such elsewhere
            self.log_unanswered(fact_topic="price")         # shows in the owner's price book: "Callers asked about..."
            self.state["offer"] = "quote"
            return self.fact_reply("That one's priced individually, so the team will give you an exact figure once "
                                   "they've seen the job." + offer, [])
        region = self.region
        asked_unit, asked_prop = pricing.unit_asked(t), pricing.property_asked(t)
        group = pricing.same_job(book, line)
        if asked_prop:
            exact = next((l for l in group if pricing.property_of(l) == asked_prop), None)
            if exact:
                line, group = exact, [exact]
        say, price = self.price_job(line), (lambda l: pricing.price_text(l, region) + pricing.per(l))
        for_prop = pricing.for_property
        lead = f"As a guide, the price for {say} is usually"
        if asked_unit and asked_unit != (line.get("unit") or "job"):
            text = (f"We don't price {say} {pricing.UNITS[asked_unit][0]}. As a guide, it's usually "
                    f"{price(line)}{for_prop(line)}.")
        elif len(group) > 1 and not asked_prop:
            text = f"{lead} " + pack.join_list([price(l) + for_prop(l) for l in group[:3]]) + "."
        elif asked_prop and pricing.property_of(line) and pricing.property_of(line) != asked_prop:
            text = (f"{lead} {price(line)}{for_prop(line)}. For a {pricing.SAY_PROPERTY.get(asked_prop, asked_prop)}, "
                    "the team will confirm the price once they've seen it.")
        else:
            note = pricing.note_of(line) if not pricing.legacy(line) else ""
            text = f"{lead} {price(line)}{for_prop(line)}" + (f", {note[:1].lower() + note[1:]}" if note else "") + "."
        if "team will confirm" not in text:
            text += " The final price is confirmed once the team has seen the property."
        self.state["offer"] = "quote"
        return self.fact_reply(text + offer, [f"price_book.{l['id']}" for l in group[:3]])

    def price_outside(self):
        """The customer names a price or budget outside the owner's range for that service: don't haggle,
        get the team on it straight away (put through on a call when forwarding allows, otherwise a callback)."""
        amount = _amount_in(self.text)
        if amount is None:
            return None
        last = next((m["text"] for m in reversed(self.conv.get("messages") or []) if m.get("role") == "agent" and m.get("text")), "")
        svc = _service_in(self.text) or self.state.get("price_svc") or (_service_in(last) if _AMOUNT.search(last) else None)
        if not svc:
            return None
        rng = (self.fields.get("price_ranges") or {}).get(svc)
        lo, hi = price_bounds(rng)
        if (lo is None or amount >= lo) and (hi is None or amount <= hi):
            return None
        said = pack.placeholder(f"price_ranges.{svc}", self.fields, self.region)
        line = (f"That's outside our usual range for {pack._say(svc)} ({said}), "
                "so it's best the team talks it through with you directly.")
        lead = self.state.setdefault("lead", {})
        lead["job"] = f"{pack.SERVICES[svc][0]}, price outside usual range ({said}): {self.text[:160]}"
        lead.setdefault("urgency", "soon")
        if self.kind == "voice":
            fw = forwarding.decide(self.tenant, "human", self.conv, fields=self.fields)
            forwarding.record(self.tenant, self.conv, "human", {**fw, "reason": "Price outside usual range"}, self.dry)
            if fw["decision"] == "forward":
                return self.forward_reply(f"{line} I'm transferring you to them now.", fw)
        return self.start_flow("quote", f"{line} I'll get them to call you straight away.")
