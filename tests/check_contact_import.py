"""Importing prospects from a CSV (app/mailer.py import_csv), e.g. the Lead Finder extension's "For Reyoz" file: the
same email updates the contact; a new email for a business that's already here (same website, business email domain
or phone) is skipped as a duplicate and reported; free mailbox domains (gmail...) never make two businesses one.
Throwaway database. One PASS/FAIL line per check."""
import os
import sys
import tempfile

os.environ["MONGO_DB"] = "va_test_contact_import"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-contact-import-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from app.models import db
from app.services import mailer  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731
db._client.drop_database("va_test_contact_import")
mailer.check_pending_later = lambda: None        # no DNS lookups here

HEAD = "email,name,business,phone,website,city,market,ad_source,ad_offer,ad_url,stage,lead_source,tags,details,notes\n"

ok(mailer.site_key("https://www.ApexRoofing.com/contact?x=1") == "apexroofing.com" and mailer.site_key("facebook.com/apex") is None,
   "a website is its domain, without www (a Facebook page isn't a business's own site)")
ok(mailer.phone_key("(214) 555-0199") == mailer.phone_key("+1 214-555-0199") == "2145550199"
   and mailer.phone_key("020 7946 0000") == mailer.phone_key("+44 20 7946 0000") and mailer.phone_key("555-0199") is None,
   "a phone is its last 10 digits, however it's written")
ok(mailer.business_keys("mike@gmail.com") == set() and ("website", "apexroofing.com") in mailer.business_keys("info@apexroofing.com"),
   "a business email's domain counts as its website; a gmail address doesn't")

r = mailer.import_csv(HEAD + "info@apexroofing.com,,Apex Roofing,(214) 555-0199,https://apexroofing.com,Dallas,US,Meta Ads,"
                      "Free inspection,https://www.facebook.com/ads/library/?id=1,lead,ads,meta-ads;roof-repair,,\n"
                      "bob@gmail.com,,Bob's Roofs,(469) 555-0100,,Plano,US,,,,lead,ads,,,\n")
ok(r["added"] == 2 and r["duplicate_count"] == 0, f"a new file: everyone is added ({r})")
c = mailer.contacts.find_one({"_id": "info@apexroofing.com"})
ok(c and c["business"] == "Apex Roofing" and c["ad_source"] == "Meta Ads" and c["lead_source"] == "ads" and "roof-repair" in c["tags"],
   "the Lead Finder's columns land where they belong")

r = mailer.import_csv(HEAD + "office@apexroofing.com,,Apex Roofing LLC,,,,,,,,,,,,\n"        # same email domain
                      "sales@apex-dallas.com,,Apex Roofing,+1 214 555 0199,https://apex-dallas.com,,,,,,,,,,\n"   # same phone
                      "jo@gmail.com,,Jo Roofing,,https://www.apexroofing.com/,,,,,,,,,,\n"   # same website
                      "info@apexroofing.com,,Apex Roofing,,,,,,,,,,,,Called once\n"    # same email: an update
                      "sam@gmail.com,,Sam's Roofing,(972) 555-0111,,,,,,,,,,,\n"     # a different business on gmail
                      "new@peakroof.com,,Peak Roofing,(972) 555-0122,https://peakroof.com,,,,,,,,,,\n"
                      "hello@peakroof.com,,Peak Roofing,,,,,,,,,,,,\n")              # a duplicate within the file
ok(r["added"] == 2 and r["updated"] == 1 and r["duplicate_count"] == 4,
   f"the same business under another email is skipped: by email domain, phone, website, and earlier in the same file ({r})")
by = {d["email"]: d for d in r["duplicates"]}
ok(by["office@apexroofing.com"]["same_as"] == "info@apexroofing.com" and by["sales@apex-dallas.com"]["by"] == "phone"
   and by["jo@gmail.com"]["by"] == "website" and by["hello@peakroof.com"]["same_as"] == "new@peakroof.com",
   "each duplicate says which contact it matches and how")
ok(mailer.contacts.find_one({"_id": "info@apexroofing.com"})["notes"] == "Called once" and mailer.contacts.find_one({"_id": "sam@gmail.com"}),
   "the same email still updates its contact; two businesses on gmail stay two")
ok(mailer.contacts.count_documents({}) == 4, "no duplicate contact was created")

r = mailer.import_csv(HEAD + "office@apexroofing.com,,Apex Roofing,,,,,,,,,,,,\n", skip_duplicates=False)
ok(r["added"] == 1 and r["duplicate_count"] == 0, "with the switch off, a second email for the same business is added")
