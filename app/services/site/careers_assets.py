"""Static copy, icons, and stylesheet for public careers pages."""
_P = {   # small line icons (24x24, stroke)
    "bolt": "M13 2 4 14h7l-1 8 9-12h-7z",
    "heart": "M12 20s-7-4.4-9-9a5 5 0 0 1 9-3 5 5 0 0 1 9 3c-2 4.6-9 9-9 9z",
    "home": "M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9",
    "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3 2",
    "info": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 11v5M12 8h.01",
    "list": "M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01",
    "check": "M9 12l2 2 4-4M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
    "steps": "M4 19h4v-4h4v-4h4V7h4",
    "upload": "M12 16V4M7 9l5-5 5 5M4 20h16",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "back": "M19 12H5M11 18l-6-6 6-6",
}


CSS = """<style>
/* the home page's width: full width with the header's side padding, so the content's left edge lines up with the
   logo; from 1800px wide the header, the content and the footer are centered together at 1680px, as on the home page */
.cw{margin:0 auto;padding:0 clamp(16px,3.5vw,72px)}
@media (min-width:1800px){.cw,.nav .wrap,footer .wrap{max-width:1680px;margin-left:auto;margin-right:auto}}
@media (max-width:620px){.cw{padding-left:20px;padding-right:20px}}
.cr-hero{border-bottom:1px solid var(--line);background:radial-gradient(900px 420px at 85% -20%,rgba(59,130,246,.22),transparent 70%),
 radial-gradient(700px 320px at -10% 120%,rgba(79,70,229,.13),transparent 70%)}
.cr-hero .cw{padding-top:clamp(28px,4vw,48px);padding-bottom:clamp(40px,6vw,76px)}
.cr-hero .crumbs{margin-bottom:clamp(24px,4vw,44px)}
.hero-grid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:clamp(28px,5vw,72px);align-items:center}
.cr-hero h1{font-size:clamp(36px,4.6vw,60px);line-height:1.05;letter-spacing:-.035em;margin:0 0 16px;color:#fff;font-weight:650}
.lede{font-size:clamp(17px,1.5vw,19.5px);line-height:1.6;color:var(--ink2);max-width:640px;margin:0 0 26px}
.acts{display:flex;gap:12px;flex-wrap:wrap}.acts .btn{font-size:15px;padding:12px 22px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.stat{padding:20px 22px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.03)}
.stat b{display:block;font-size:30px;font-weight:650;color:#fff;letter-spacing:-.02em;line-height:1.15}.stat span{font-size:14px;color:var(--mut)}
.blk{padding:clamp(44px,6vw,80px) 0}.blk+.blk{border-top:1px solid var(--line)}
.sh{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap;margin-bottom:26px}
.sh h2{font-size:clamp(24px,2.4vw,32px);letter-spacing:-.02em;margin:0;color:#fff;font-weight:650}
.sh p{margin:6px 0 0;color:var(--mut);font-size:15.5px}
.pills{display:flex;gap:8px;flex-wrap:wrap}
.pill{font-size:13.5px;font-weight:600;padding:7px 14px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);text-decoration:none;background:rgba(255,255,255,.02)}
.pill:hover{color:#fff;border-color:#3b82f6}.pill span{color:var(--mut);margin-left:5px;font-weight:500}
.team{scroll-margin-top:90px}.team+.team{margin-top:36px}
.team h3{display:flex;align-items:center;gap:10px;font-size:12.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
.team h3::after{content:"";flex:1;height:1px;background:var(--line)}
.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.rc{display:flex;flex-direction:column;gap:12px;padding:24px;border-radius:18px;border:1px solid var(--line);
 background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.01));text-decoration:none;color:var(--ink2);transition:border-color .2s,transform .2s,background .2s}
.rc:hover{border-color:rgba(96,165,250,.5);transform:translateY(-2px);background:linear-gradient(180deg,rgba(59,130,246,.08),rgba(255,255,255,.01))}
.rc b{font-size:19px;color:#fff;font-weight:600;line-height:1.3}
.rc p{margin:0;font-size:15px;line-height:1.6}
.rc .foot{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:auto;padding-top:6px}
.rc .go{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:650;color:#7fb0ff;white-space:nowrap}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{display:inline-block;font-size:12.5px;font-weight:600;padding:3px 10px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);white-space:nowrap}
.chip.hi{border-color:rgba(74,222,128,.4);color:#86efac;background:rgba(74,222,128,.06)}
.why{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.wc{padding:22px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.02)}
.ibox{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;background:rgba(59,130,246,.14);color:#7fb0ff;flex:none}
.wc .ibox{margin-bottom:14px}
.wc b{display:block;color:#fff;font-size:16.5px;margin-bottom:6px}.wc p{margin:0;font-size:14.5px;line-height:1.6;color:var(--ink2)}
.flow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px;counter-reset:f;list-style:none;padding:0;margin:0}
.flow li{counter-increment:f;padding:20px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.02);margin:0}
.flow li::before{content:counter(f);display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:rgba(59,130,246,.18);color:#7fb0ff;font-weight:700;font-size:14px;margin-bottom:12px}
.flow b{display:block;color:#fff;margin-bottom:4px;font-size:15.5px}.flow span{font-size:14px;line-height:1.55;color:var(--ink2)}
.band{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;padding:clamp(24px,3vw,36px);border-radius:20px;
 border:1px solid rgba(96,165,250,.3);background:radial-gradient(600px 200px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.band h2{margin:0 0 6px;color:#fff;font-size:22px}.band p{margin:0;color:var(--ink2)}
/* /careers: the hero, its numbers in one divided row, the roles as a list by team beside a sticky team menu, the steps
   as a timeline */
.cr-top .cw{padding-bottom:0}
.kick{margin:0 0 14px;font-size:15px;font-weight:600;color:#7fb0ff}
.cr-top h1{font-size:clamp(38px,5vw,68px);max-width:980px;letter-spacing:-.04em}
.cr-top .lede{max-width:720px}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:clamp(36px,5vw,60px) 0 0;border-top:1px solid var(--line)}
.kpis>div{padding:22px 24px 30px;border-left:1px solid var(--line)}.kpis>div:first-child{border-left:0;padding-left:0}
.kpis dd{margin:0;font-size:clamp(26px,2.6vw,36px);font-weight:650;color:#fff;letter-spacing:-.02em;line-height:1.1}
.kpis dt{order:2;font-size:14px;color:var(--mut);margin-top:6px}.kpis>div{display:flex;flex-direction:column}
#roles{scroll-margin-top:70px}
.roles-grid{display:grid;grid-template-columns:230px minmax(0,1fr);gap:clamp(28px,4vw,64px);align-items:start}
.tnav .in{position:sticky;top:96px;display:grid;gap:2px}
.tnav a{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 14px;border-radius:10px;color:var(--ink2);
 text-decoration:none;font-size:15px;font-weight:500}
.tnav a span{font-size:13px;color:var(--mut);font-variant-numeric:tabular-nums}
.tnav a:hover{background:rgba(255,255,255,.04);color:#fff}
.tnav a[aria-current="true"]{background:rgba(59,130,246,.12);color:#fff}.tnav a[aria-current="true"] span{color:#93c5fd}
.tsec{scroll-margin-top:96px}.tsec+.tsec{margin-top:clamp(32px,4vw,48px)}
.th{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 12px;margin:0 0 14px}
.th h3{margin:0;font-size:20px;color:#fff;font-weight:600;letter-spacing:-.01em}.th>span{font-size:14px;color:var(--mut)}
.th p{flex-basis:100%;margin:0;font-size:15px;color:var(--ink2)}
.jlist{border:1px solid var(--line);border-radius:18px;overflow:hidden;background:rgba(255,255,255,.015)}
.jr{display:grid;grid-template-columns:minmax(0,1fr) auto 34px;gap:12px 28px;align-items:center;padding:22px 26px;
 border-top:1px solid var(--line);color:inherit;text-decoration:none;transition:background .15s}
.jr:first-child{border-top:0}
.jr:hover{background:rgba(59,130,246,.07)}
.jr-main b{display:block;color:#fff;font-size:17.5px;font-weight:600;line-height:1.35}
.jr-main>span{display:block;margin-top:4px;font-size:15px;line-height:1.55;color:var(--ink2)}
.jr-meta{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.jr-meta span{font-size:13px;font-weight:600;padding:4px 11px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);white-space:nowrap}
.jr-meta .hi{border-color:rgba(74,222,128,.4);color:#86efac;background:rgba(74,222,128,.06)}
.jr.filled .jr-main b{color:var(--ink2)}.jr-meta .done{border-color:rgba(148,163,184,.35);color:var(--mut);background:rgba(148,163,184,.06)}
.jr-go{display:grid;place-items:center;width:34px;height:34px;border-radius:50%;border:1px solid var(--line2);color:var(--ink2);
 transition:background .15s,color .15s,border-color .15s,transform .15s}
.jr:hover .jr-go{background:#2563eb;border-color:#2563eb;color:#fff;transform:translateX(2px)}
/* why work here and how we hire: no boxes */
.why .wc{padding:24px 0 0;border:0;border-top:1px solid var(--line2);border-radius:0;background:none}
.flow:not(.next) li{position:relative;padding:0 18px 0 0;border:0;border-radius:0;background:none}
.flow:not(.next) li::before{position:relative;z-index:1;width:36px;height:36px;margin-bottom:18px;background:#0a1129;border:1px solid rgba(96,165,250,.5);color:#93c5fd}
.flow:not(.next) li::after{content:"";position:absolute;left:44px;right:8px;top:18px;height:1px;background:linear-gradient(90deg,rgba(96,165,250,.45),rgba(96,165,250,.08))}
.flow:not(.next) li:last-child::after{display:none}
@media (max-width:1080px){.flow:not(.next){grid-template-columns:1fr;gap:0}
 .flow:not(.next) li{display:grid;grid-template-columns:36px minmax(0,1fr);column-gap:18px;padding:0 0 24px}
 .flow:not(.next) li::before{grid-row:1/span 2;margin:0}
 .flow:not(.next) li::after{left:18px;right:auto;top:40px;bottom:4px;width:1px;height:auto;background:rgba(96,165,250,.3)}
 .flow:not(.next) li b{margin-top:6px}}
@media (max-width:980px){.roles-grid{grid-template-columns:minmax(0,1fr);gap:20px}.tnav{min-width:0}
 .tnav .in{position:static;display:flex;gap:8px;overflow-x:auto;padding-bottom:4px;scrollbar-width:none}
 .tnav a{flex:none;border:1px solid var(--line2);border-radius:999px;padding:7px 14px;font-size:14px}
 .jr{grid-template-columns:minmax(0,1fr) 34px}.jr-meta{grid-row:2;justify-content:flex-start}.jr-go{grid-row:1/span 2}}
@media (max-width:720px){.kpis{grid-template-columns:1fr 1fr}.kpis>div:nth-child(3){border-left:0;padding-left:0}
 .kpis>div:nth-child(n+3){border-top:1px solid var(--line)}.jr{padding:18px}.jr-go{display:none}.jr{grid-template-columns:1fr}}
/* a role */
.rbody{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:clamp(28px,4vw,48px);align-items:start;padding-top:clamp(32px,4vw,56px);padding-bottom:clamp(56px,7vw,96px)}
.stackc{display:grid;gap:20px;min-width:0}
.card{padding:clamp(22px,2.6vw,32px);border-radius:20px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.01))}
.card h2{display:flex;align-items:center;gap:12px;font-size:20px;color:#fff;margin:0 0 16px;letter-spacing:-.01em;font-weight:600}
.card h2 .ibox{width:34px;height:34px;border-radius:9px}
.card>p{margin:0;font-size:16.5px;line-height:1.75;color:var(--ink2)}
.ck{list-style:none;padding:0;margin:0;display:grid;gap:12px}
.ck li{position:relative;padding-left:34px;margin:0;font-size:16px;line-height:1.6;color:var(--ink2)}
.ck li::before{content:"";position:absolute;left:0;top:2px;width:22px;height:22px;border-radius:50%;background:rgba(74,222,128,.13)}
.ck li::after{content:"";position:absolute;left:7px;top:8px;width:8px;height:4.5px;border-left:2px solid #4ade80;border-bottom:2px solid #4ade80;transform:rotate(-45deg)}
.ck.blue li::before{background:rgba(96,165,250,.14)}.ck.blue li::after{border-color:#7fb0ff}
.rside .in{position:sticky;top:92px;display:grid;gap:16px}
.facts{display:grid;gap:0;padding:6px 20px;border-radius:18px;border:1px solid var(--line);background:rgba(255,255,255,.025)}
.facts div{display:flex;justify-content:space-between;gap:12px;padding:13px 0;font-size:14.5px}.facts div+div{border-top:1px solid var(--line)}
.facts span{color:var(--mut)}.facts b{color:#fff;text-align:right;font-weight:600}
.cta-side{padding:22px;border-radius:18px;border:1px solid rgba(96,165,250,.3);background:radial-gradient(300px 140px at 0 0,rgba(59,130,246,.2),transparent),#0a1129}
.cta-side b{display:block;color:#fff;font-size:17px;margin-bottom:6px}.cta-side p{margin:0 0 16px;font-size:14.5px;color:var(--ink2);line-height:1.55}
.cta-side .btn{width:100%;justify-content:center;font-size:15px;padding:12px 18px}
.others{padding:18px 20px;border-radius:18px;border:1px solid var(--line)}
.others h3{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 8px;font-weight:600}
.others a{display:flex;justify-content:space-between;gap:10px;padding:9px 0;color:var(--ink2);text-decoration:none;font-size:14.5px}
.others a+a{border-top:1px solid var(--line)}.others a:hover{color:#fff}.others a small{color:var(--mut);white-space:nowrap}
/* the form */
.apply{scroll-margin-top:90px;border-color:rgba(96,165,250,.3);background:radial-gradient(700px 240px at 0 0,rgba(59,130,246,.13),transparent),#0a1129}
.apply .intro{margin:-6px 0 24px;color:var(--ink2);font-size:15.5px}
.fs{border:0;padding:0;margin:0}.fs+.fs{margin-top:28px;padding-top:24px;border-top:1px solid var(--line)}
.fs legend{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:600;color:#fff;margin:0 0 16px;padding:0}
.fs legend i{font-style:normal;display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:rgba(59,130,246,.2);color:#93c5fd;font-size:12.5px;font-weight:700}
.fg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 18px}
.fg .full{grid-column:1/-1}
.fl label{display:block;font-size:14px;font-weight:600;color:#fff;margin-bottom:7px}.fl label small{font-weight:400;color:var(--mut)}
.fl input,.fl select,.fl textarea{width:100%;font:inherit;font-size:15.5px;color:var(--ink);background:#060b1d;border:1px solid var(--line2);
 border-radius:11px;padding:12px 14px;transition:border-color .15s}
.fl input,.fl select{height:52px}
.fl input:hover,.fl select:hover,.fl textarea:hover{border-color:rgba(255,255,255,.24)}
/* dropdowns: our own arrow, a dark list of options (the page's light text on the browser's white list was unreadable),
   the placeholder dimmed until something is chosen */
.selw{position:relative;display:block}
.selw::after{content:"";position:absolute;right:17px;top:50%;width:8px;height:8px;margin-top:-6px;border-right:2px solid var(--ink2);
 border-bottom:2px solid var(--ink2);transform:rotate(45deg);pointer-events:none}
.fl select{-webkit-appearance:none;appearance:none;padding-right:44px;cursor:pointer;color-scheme:dark;text-overflow:ellipsis}
.fl select option{background:#0a1129;color:#eef2fb}
.fl select:has(option[value=""]:checked){color:var(--mut)}
/* with the script (careers.js): our own button and list in place of the browser's */
.selw.js select{position:absolute;inset:0;opacity:0;pointer-events:none}
.sel-btn{display:block;width:100%;height:52px;text-align:left;font:inherit;font-size:15.5px;color:var(--ink);background:#060b1d;
 border:1px solid var(--line2);border-radius:11px;padding:0 44px 0 14px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
 transition:border-color .15s}
.sel-btn:hover{border-color:rgba(255,255,255,.24)}.sel-btn:focus-visible,.sel-btn[aria-expanded="true"]{outline:2px solid #3b82f6;outline-offset:1px;border-color:transparent}
.sel-btn.ph{color:var(--mut)}.sel-btn.bad{border-color:rgba(248,113,113,.7)}
.sel-list{position:absolute;left:0;right:0;top:calc(100% + 6px);z-index:30;margin:0;padding:6px;list-style:none;max-height:300px;overflow-y:auto;
 background:#0b1230;border:1px solid var(--line2);border-radius:12px;box-shadow:0 24px 48px -16px rgba(0,0,0,.7)}
.sel-list.up{top:auto;bottom:calc(100% + 6px)}
.sel-list li{position:relative;margin:0;padding:10px 36px 10px 12px;border-radius:8px;font-size:15px;line-height:1.4;color:var(--ink);cursor:pointer}
.sel-list li.none{color:var(--mut)}
.sel-list li.act{background:rgba(59,130,246,.16)}
.sel-list li[aria-selected="true"]{color:#fff;font-weight:600}
.sel-list li[aria-selected="true"]::after{content:"";position:absolute;right:14px;top:50%;width:5px;height:10px;margin-top:-7px;
 border-right:2px solid #60a5fa;border-bottom:2px solid #60a5fa;transform:rotate(45deg)}
.money{display:grid;grid-template-columns:minmax(128px,32%) minmax(0,1fr);gap:8px}.money select{padding-right:36px}.money .selw::after{right:15px}
.fl textarea{min-height:124px;resize:vertical;line-height:1.55}
.fl input:focus,.fl select:focus,.fl textarea:focus{outline:2px solid #3b82f6;outline-offset:1px;border-color:transparent}
.fl .hint{font-size:13px;color:var(--mut);margin-top:6px}
.drop{position:relative;display:flex;align-items:center;gap:16px;padding:22px;border-radius:14px;border:1.5px dashed rgba(96,165,250,.45);
 background:rgba(59,130,246,.05);cursor:pointer;transition:background .15s,border-color .15s}
.drop:hover,.drop.over{background:rgba(59,130,246,.1);border-color:#60a5fa}.drop:focus-within{outline:2px solid #3b82f6;outline-offset:2px}
.drop input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.drop .ibox{width:46px;height:46px;border-radius:12px}
.drop b{display:block;color:#fff;font-size:15.5px}.drop span{font-size:13.5px;color:var(--mut)}
.drop.has b{color:#86efac}.drop.bad b{color:#fca5a5}
.consent{display:flex;gap:12px;align-items:flex-start;font-size:14.5px;line-height:1.6;color:var(--ink2);margin-top:26px}
.consent input{margin-top:3px;width:18px;height:18px;flex:none;accent-color:#3b82f6}
.submit{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-top:22px}
.submit .btn{font-size:16px;padding:13px 28px;border:0;cursor:pointer}.submit span{font-size:14px;color:var(--mut)}
.err{display:flex;gap:10px;align-items:flex-start;padding:13px 16px;border-radius:12px;border:1px solid rgba(248,113,113,.45);background:rgba(248,113,113,.1);color:#fecaca;margin:0 0 22px}
.hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
/* short pages (the thank-you page): the footer sits at the bottom of the window, not halfway up */
body{min-height:100vh;display:flex;flex-direction:column}body>main{flex:1 0 auto}
.done{max-width:720px;margin:0 auto;text-align:center;padding:clamp(20px,4vw,48px) 0 0}
.done p{margin:0 auto 4px;max-width:600px}
.flow.next{grid-template-columns:repeat(4,minmax(0,1fr))}
.done .ibox{width:64px;height:64px;border-radius:50%;margin:0 auto 22px;background:rgba(74,222,128,.14);color:#4ade80}
.done h1{font-size:clamp(30px,3.4vw,42px);color:#fff;letter-spacing:-.03em;margin:0 0 12px}.done p{color:var(--ink2);font-size:17px;line-height:1.65;margin:0 0 12px}
.done .acts{justify-content:center;margin-top:26px}
@media (max-width:1080px){.why{grid-template-columns:repeat(2,minmax(0,1fr))}.flow{grid-template-columns:repeat(3,minmax(0,1fr))}.flow.next{grid-template-columns:repeat(2,minmax(0,1fr))}}
.role-hero{grid-template-columns:minmax(0,1.6fr) minmax(280px,380px)}
@media (max-width:980px){.hero-grid,.role-hero{grid-template-columns:1fr}.rbody{grid-template-columns:1fr}.rside{display:none}}
@media (max-width:720px){.grid2{grid-template-columns:1fr}.fg{grid-template-columns:1fr}.flow,.flow.next{grid-template-columns:1fr}
 .rc{padding:20px}.sh{align-items:flex-start}}
@media (max-width:520px){.why{grid-template-columns:1fr}.stat b{font-size:25px}.acts .btn{flex:1;justify-content:center}}
</style>"""


WHY = [("bolt", "Real ownership", "A small team means your work ships and your ideas get used. No layers between you and the people who decide."),
       ("heart", "A product owners need", "Every missed call is a lost job for a roofer. You'll help local businesses answer every one of them."),
       ("home", "An office in Lahore", "Most roles work from our office in Johar Town, Lahore; engineering roles are remote, "
        "from anywhere. Calling and sales roles work US business hours."),
       ("clock", "Quick, clear hiring", "We read every application and reply within a week. You'll know the pay and hours before you say yes.")]


TEAM_LINE = {"sales": "Find the owners who miss calls, and show them what Reyoz does.",
             "engineering": "Build the product that answers the phone.",
             "quality": "Make sure every release, and every call, is right.",
             "growth": "Partnerships that bring us customers.",
             "people": "Hire well, and look after the people who join."}


HOW = [("Apply", "Send the form with your CV."),
       ("We read it", "If your experience fits, we contact you by email or phone within a week."),
       ("A short call", "15 to 20 minutes about you and the role."),
       ("Interview", "Experience and skills valitidation, with a few practical questions."),
       ("Offer", "The pay, the hours and the start date, in writing.")]


SCRIPT = '<script src="/site/careers.js" defer></script>'

