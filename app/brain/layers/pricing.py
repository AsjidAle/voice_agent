"""Layer: Pricing. How much a job costs, from the business's price book (app/pricing.py) and price facts, and a
price or budget outside its range. Asked at any point; part-way through taking details it's answered and the
details carry on (Wrap-up).

Steps, in run() order: price_outside, price_book_reply. Price facts are answered by the Questions layer's fact step
through price_fact here.
"""
import re

from ... import pricing
from ...industry import roofing_guttering as pack
from .. import forwarding, understand
from .common import _AMOUNT, _INCLUDES, _service_in

# "how much to repoint my chimney?", "what do you charge per square metre?": a price for a job (the price book)
_PRICE_ASK = re.compile(r"\b(how much|what (would|will|does|do|is) (it|you|that|this|the job) (cost|charge|be)|what do you charge|"
                        r"(the |your |a )?(cost|price|prices|pricing|charge|charges|rates?) (of|for|to|on)|ballpark|rough (price|cost|idea)|"
                        r"price (list|guide)|per (square|hour|day|met(re|er)|f(oo|ee)t|linear))\b", re.I)

# ...but not the price of the quote itself, payment, finance or the call-out fee (other answers cover those)
_PRICE_NOT = re.compile(r"\b(free (quote|estimate|inspection|survey)s?|call[- ]?out|deposit|finance|instal?ments?|vat\b|"
                        r"pay(ment)? (by|with|in|plan|options?|methods?)|by card|in cash|discounts?|"
                        r"(a|the|your|for) (free )?(quote|estimate|quotes|estimates)\b)", re.I)
_GERUND = {"replace": "replacing", "fix": "fixing", "repair": "repairing", "clean": "cleaning", "fit": "fitting",
           "install": "installing", "remove": "removing", "reseal": "resealing", "repoint": "repointing", "renew": "renewing",
           "paint": "painting", "clear": "clearing", "supply": "supplying", "rebuild": "rebuilding", "re-roof": "re-roofing",
           "reroof": "re-roofing", "unblock": "unblocking", "treat": "treating", "seal": "sealing", "inspect": "inspecting",
           "survey": "surveying", "lay": "laying", "build": "building", "strip": "stripping", "felt": "felting"}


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
            note = line.get("note") if not pricing.legacy(line) else ""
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
                return self.forward_reply(f"{line} I'm putting you through to them now.", fw)
        return self.start_flow("quote", f"{line} I'll get them to call you straight away.")
