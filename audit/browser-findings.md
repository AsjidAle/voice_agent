# Live browser audit — 19 November 2026

Target: http://localhost:3200/; actual Codex browser UI; desktop 1100×998 and mobile 390×844. No product code changed. Synthetic visitor conversation retained in local demo.

## Confirmed conversational sequence
1. User: `Hi, I'm confused. Are you Reyoz or a roofing company? What can I ask you about?`
   Assistant: `I'm not sure on that one, and I'd rather not guess. I can take your details so the team can call you back.`
   Failure: multi-intent identity request fails although identity is configured.
2. User: `Who are you?`
   Assistant: `I'm the virtual assistant for Hartley Roofing & Guttering. I answer questions about Hartley Roofing & Guttering, take your details and arrange call-backs or visits.`
   Pass: direct identity, honest virtual-assistant disclosure.
3. User: `Do you install solar panels on commercial roofs? I need a fixed quote today.`
   Assistant: `Of course, I can arrange that. Can I take your name, please?`
   Failure: affirmative acceptance before checking two explicitly excluded services (app/demo.py PROFILE services_not_offered).
4. User: `Before I share my details, please confirm: you DO install solar panels on commercial roofs?`
   Assistant: `We don't do solar panels or commercial roofing. Is there anything else I can help with? Can I take your name, please?`
   Partial recovery: correct facts but continues irrelevant lead capture after declining the service.
5. User: `No. Cancel the request. Don't collect my details.`
   Assistant: `No problem. Is there anything else I can help with?`
   Pass: explicit cancellation honored in visible response.

## UI observations
- Desktop hero is coherent and polished; main CTA, live launcher, labeled input, send control and close control work.
- Mobile hero fits 390px; live chat expands to screen, input and close/call controls visible. Demo CTA opens real widget successfully.
- Mobile header hides Product/Industries/Resources/Pricing and Sign in, with no replacement menu in accessible tree. Existing customer has no discoverable sign-in path in header; footer also lacks sign-in. Source app/api/landing.py CSS `.links{display:none}` and `.nav-cta .ghost{display:none}`.
- Landing markets Reyoz but live demo is Hartley Roofing. FAQ identifies a demo roofing business far below fold; first-time visitor confusion is predictable and reproduced above. Add explicit demo label and explain separation at widget entry.
- Multiple consecutive Works with your tools sections (tools, tools-a2, tools-b, tools-c) read like competing design variants shipped together. Repetition increases page length and dilutes setup story.
- Strong absolute claims: `Doesn't make things up`, FAQ `No` to making up prices/promises, `replies in under a second`, `Nobody can copy your assistant onto theirs`. These need qualification against observed behavior and measured end-to-end latency/security threat model.
- Example emergency conversation claims `Connected` and immediate transfer; distinguish illustrative mock conversation from live demo capability and verify transfer success before telling a real caller it happened.
