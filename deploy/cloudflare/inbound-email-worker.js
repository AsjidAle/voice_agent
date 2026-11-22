// Cloudflare Email Worker for reyoz.com: delivers each email exactly as Email Routing did before (to your
// Gmail), and sends a copy to the Reyoz platform admin (Email › Inbox). See docs/email-routing.md.
//
// Settings (Workers › this worker › Settings › Variables and Secrets):
//   INBOUND_URL           https://reyoz.com/api/mail/inbound
//   INBOUND_EMAIL_SECRET  (secret) the same value as INBOUND_EMAIL_SECRET on Render
//   FORWARD_TO            the Gmail address mail is delivered to (must be a verified destination in Email Routing)
//   FORWARD_ROUTES        optional JSON, a different destination per address:
//                         {"billing@reyoz.com": "accounts@example.com"}
export default {
  async email(message, env, ctx) {
    const to = (message.to || "").toLowerCase();
    let raw = null;
    try {
      raw = await new Response(message.raw).arrayBuffer();
    } catch (e) { /* still deliver below */ }

    if (raw && env.INBOUND_URL && env.INBOUND_EMAIL_SECRET) {
      // a copy for the admin; a failure here never stops the real delivery
      ctx.waitUntil(fetch(env.INBOUND_URL, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${env.INBOUND_EMAIL_SECRET}`,
          "Content-Type": "message/rfc822",
          "X-Envelope-To": to,
          "X-Envelope-From": (message.from || "").toLowerCase(),
        },
        body: raw,
      }).catch(() => {}));
    }

    let routes = {};
    try { routes = JSON.parse(env.FORWARD_ROUTES || "{}"); } catch (e) { routes = {}; }
    const dest = routes[to] || env.FORWARD_TO;
    if (dest) await message.forward(dest);
  },
};
