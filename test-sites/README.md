# Demo roofer websites

Eight made-up roofing and guttering businesses, each with its own static website, for testing Reyoz the way a
customer uses it: sign the business up on reyoz.com with its website, let Reyoz read the site, install the widget,
and talk to it.

Each website says in its footer that it's a demo and not a real business, and tells search engines not to list it
(`noindex`). The Reyoz crawler still reads it like any other website. Phone numbers are in ranges kept for fiction
(US 555-01xx; UK Ofcom drama numbers 0113/0118/0161 496 0xxx and 07700 900xxx), so they never reach a real person.
Email addresses are on the demo domains and don't receive mail.

| Website | Business | Where | What it's like |
|---|---|---|---|
| copperbend-roofing.reyoz.com | Copperbend Roofing & Restoration | Fort Worth, TX | Storm and hail damage, insurance claims, 24/7 emergency tarping, financing, blog |
| wrenfield-roofing.reyoz.com | Wrenfield Roofing | Charlotte, NC | Owner-operator, 4-person crew. **No emergency service, no prices online**, doesn't work in South Carolina |
| saltmarsh-roof-pros.reyoz.com | Saltmarsh Roof Pros | Tampa & Sarasota, FL | **Two offices** with different numbers; tile, metal, shingle; 24/7 storm line only in hurricane season; price table |
| brightrun-gutters.reyoz.com | Brightrun Gutters | Columbus, OH | **Gutters only** (no roofing); full price list; cleaning plans; no emergencies |
| sunvault-roofing.reyoz.com | Sunvault Roofing | Phoenix, AZ | Foam flat roofs, tile underlayment; **summer hours differ**; 24/7 only in monsoon season; a **Spanish** page |
| calderstone-roofing.reyoz.com | Calderstone Roofing | Leeds, UK | Full service; 24/7 emergencies with a **call-out fee** (day and evening rates); postcode areas and excluded postcodes |
| oakmere-roofline.reyoz.com | Oakmere Roofline | Reading, UK | **Roofline and guttering only**: fascias, soffits, gutter clearing, roof cleaning; no emergencies; prices inc. VAT |
| redbrick-flat-roofing.reyoz.com | Redbrick Flat Roofing | Manchester, UK | **Flat roofs only**; prices per m²; 24/7 temporary repairs; weather limits on GRP |

Every website has a home page, Services, Areas we cover / Service areas, About, FAQ and Contact; most also have Prices,
an extra page (Financing, En español) or advice articles.

## Change or add a business

Each business is one file in `sites/` (a `SITE` dictionary: name, phone, hours, services, areas, prices, FAQ...).
Edit it, or copy one to add a business, then build:

```
python3 test-sites/build.py
```

The websites are written to `test-sites/public/<slug>/`. To look at one locally, serve that folder as the site's root
(links start with `/`):

```
python3 -m http.server 8000 --directory test-sites/public/copperbend-roofing
```

## Put them online (free): Cloudflare Pages

reyoz.com's DNS is already on Cloudflare, so Cloudflare Pages is the simplest free host: free for static sites,
HTTPS included, and the `<slug>.reyoz.com` DNS record is created for you.

1. Sign in to Cloudflare from this machine, once: `npx wrangler login` (use the account that holds reyoz.com).
2. Upload every website: `test-sites/deploy.sh`. Each one becomes a Pages project called `rz-<slug>`, live at
   `https://rz-<slug>.pages.dev`.
3. For each project, add its domain: Cloudflare dashboard → Workers & Pages → `rz-<slug>` → Custom domains →
   Set up a custom domain → `<slug>.reyoz.com`. Cloudflare adds the DNS record; HTTPS works within a few minutes.

To update later, run `test-sites/deploy.sh` again (or `test-sites/deploy.sh <slug>` for one).

## Sign the businesses up and install the widget

Do this the normal way, as a customer would:

1. Sign up on reyoz.com for each business, giving `https://<slug>.reyoz.com` as the website. Choose the region that
   matches (US or UK).
2. In the business's dashboard → Website widget → Install, copy the install code and the verification tag.
3. Paste both, exactly as copied, into `test-sites/widget/<slug>.html` (one file per business, already there). The
   build puts the `<meta>` tag in every page's `<head>` and the install code at the end of every page.
4. Deploy again (`test-sites/deploy.sh <slug>`), then press the check on the Install screen.
