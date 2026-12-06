# Reyoz Lead Finder (Chrome extension)

Finds businesses running Meta ads for a keyword in a country, gathers their email and phone from their website,
checks each one on Google Maps, and exports a CSV ready for the Reyoz import.

## Install (once)
1. Chrome → `chrome://extensions` → switch on **Developer mode** (top right).
2. **Load unpacked** → choose this folder (`extensions/ad-library-leads`).
3. Pin "Reyoz Lead Finder" from the puzzle-piece menu.

## Use
1. Click the icon, pick the **country**, type the **keyword** (e.g. `roof repair`), and how many businesses to find.
2. **Start.** It opens the Ad Library search in the next tab, scrolls it and collects the advertisers, then for each one:
   - opens the website from its ad in the next tab (plus its contact page, and the home page when the ad led to a
     landing page) and reads emails (mailto links, the page text, Cloudflare-protected addresses), phones and the address;
   - opens Google Maps in the next tab: searched by the website's phone, or by name and city/country; checks it's the
     same business (same phone and/or website: "Verified"), and takes the phone, website, address, rating and category;
   - with no website in the ad, finds the business on Google Maps and reads the website listed there.
   Tabs close after each business (Options: keep them open). Leave the window alone while it runs.
3. **Results** shows everything live. **Export for Reyoz** = businesses with an email, duplicates left out; import
   it in Reyoz: Platform admin → Email → Contacts → **Import CSV**. **Export everything** = every business, with or
   without an email (a call list), and the Google Maps check.

## Duplicates
- In the extension: the same business found again (same Facebook page, website, email domain, email or phone), in
  this run or an earlier one, is marked "Duplicate" and left out of the export. Options: "Skip businesses found in
  earlier runs"; Results → "Forget earlier runs" to start fresh.
- In Reyoz: the import skips a business it already has under another email (same website, email domain or phone) and
  lists them; the same email updates its contact.

## Good to know
- Many US contractors' websites block visitors from other countries; the row then says so. A US VPN gets past it
  (the Google Maps details are still filled in).
- If Google asks "are you a robot", the run pauses: solve it in the Maps tab and press **Resume**. Keep the pace
  sensible (Options: seconds between businesses).
- `business.facebook.com` may need you logged in to Facebook; `www.facebook.com` works without (Options).
- Facebook's keyword search is loose; "Only advertisers whose ads are about the keyword" (on) leaves out shops,
  car ads and the like.
- Reads pages in English (Facebook's "Library ID" / "Sponsored" labels).
- Big runs (up to 20,000) go in batches of about 100: read the Ad Library, look those up, back to the Ad Library
  tab for the next 100. Leave that tab open and the Chrome window not minimised (Chrome stops loading hidden pages).
- **Resume** carries on the same run: what's already looked up is kept and never done again, the ones that failed
  are tried again, and it uses the number in "Businesses to find" now (so a finished run can be made bigger).
  It stops by itself when the Ad Library has no more ads.
