"""Stylesheet and pillar metadata for industry, comparison, FAQ, and blog guide pages."""
from app.services.site.pages_assets import CSS as BASE_CSS

CSS = BASE_CSS + """
.phead .sub{font-size:clamp(17px,1.6vw,20px);color:var(--ink2);max-width:760px;margin:0 0 24px;line-height:1.6}
.phead .acts{display:flex;gap:12px;flex-wrap:wrap}.phead .acts .btn{font-size:15px;padding:12px 22px}
.page{padding-top:clamp(36px,4vw,56px);padding-bottom:clamp(64px,7vw,104px);display:grid;gap:28px}
.page article{max-width:none}.page article>*{max-width:860px}
/* card grids use the full width: 4 a row on big screens (3 when the count divides into rows of 3), then 2, then 1 */
.page .cards{max-width:none!important;grid-template-columns:repeat(4,minmax(0,1fr))}
.page .cards.c3{grid-template-columns:repeat(3,minmax(0,1fr))}
@media (max-width:1100px){.page .cards,.page .cards.c3{grid-template-columns:repeat(2,minmax(0,1fr))}}
/* no box round the words on these pages: they sit on the page, so the text gets the width (most of all on a phone) */
.page article{padding:0;border:0;border-radius:0;background:none}
/* reading pages (an industry, a comparison, a post): the words, and beside them a sticky "On this page" and a sign-up box */
/* the home page's width: full width with the header's side padding (content lines up with the logo); from 1800px wide
   the header, the page and the footer are centered together at 1680px, as on the home page */
@media (min-width:1800px){.wrap,.nav .wrap{max-width:1680px;margin-left:auto;margin-right:auto}}
.rd .phead h1{max-width:920px;font-size:clamp(31px,3.4vw,50px);line-height:1.1}
.rd .phead .sub{max-width:760px}
@media (min-width:1101px){.rd .page .cards.c3{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:620px){.page .cards,.page .cards.c3{grid-template-columns:1fr}}
/* laptops: the words, and one column beside them ("On this page" and the sign-up box); big screens: "On this page" on
   the left, the words in the middle, the sign-up box on the right, so the width is used and the lines stay readable */
.rdg{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:clamp(40px,4vw,72px);align-items:start}
.rtoc{display:none}.rtoc .in{position:sticky;top:96px}
@media (min-width:1360px){.rdg:not(.notoc){grid-template-columns:230px minmax(0,1fr) 300px}.rdg:not(.notoc) .rtoc{display:block}
 .rdg:not(.notoc) .rside .toc{display:none}}
.rdg article{font-size:17px;line-height:1.75}
.rd .rdg article>*{max-width:800px}
.rdg article .lead{font-size:19.5px;line-height:1.6;color:var(--ink);margin:0 0 8px}
.rdg article p{margin:0 0 18px}
.rdg article h2{font-size:clamp(22px,2vw,27px);line-height:1.25;letter-spacing:-.015em;margin:52px 0 14px;scroll-margin-top:96px}
.rdg article>h2:first-child,.rdg article>.tocm+h2{margin-top:0}
.rdg article h3{font-size:19px;margin:30px 0 8px}
.rdg .two{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}.rdg .two .it{font-size:15.5px;line-height:1.6}
.rdg article li{margin:8px 0}
.rdg article ul,.rdg article ol{margin:0 0 20px}
.rd .rdg article .cards{grid-template-columns:repeat(2,minmax(0,1fr));max-width:none!important}
.rside .in{position:sticky;top:96px;display:grid;gap:22px}
.toc h2{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--mut);margin:0 0 10px;font-weight:600}
.toc ol{list-style:none;margin:0;padding:0;border-left:1px solid var(--line)}
.toc li{margin:0}.toc a{display:block;padding:6px 14px;margin-left:-1px;border-left:2px solid transparent;color:var(--ink2);text-decoration:none;font-size:14px;line-height:1.45}
.toc a:hover{color:#fff;border-left-color:#3b82f6}
.sidecta{padding:20px;border-radius:16px;border:1px solid rgba(96,165,250,.3);background:radial-gradient(300px 120px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.sidecta b{display:block;color:#fff;font-size:16px;margin-bottom:6px}.sidecta p{margin:0 0 14px;font-size:14px;color:var(--ink2);line-height:1.55}
.sidecta .btn{font-size:14px;padding:10px 18px}
.rdg details.tocm{display:none;border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin:0 0 26px;background:rgba(255,255,255,.02)}
.tocm ol{list-style:none;margin:10px 0 0;padding:0}.tocm li{margin:0}.tocm a{display:block;padding:7px 0;color:var(--ink2);text-decoration:none;font-size:15px;border-top:1px solid var(--line)}
@media (max-width:1000px){.rdg{grid-template-columns:1fr}.rside,.rtoc{display:none!important}.rdg details.tocm{display:block}}
@media (max-width:620px){.wrap{padding-left:20px;padding-right:20px}.rdg article{font-size:16.5px}.rdg article .lead{font-size:18px}
 .rd .rdg article .cards{grid-template-columns:1fr}.rdg article h2{margin-top:42px}
 .rd .phead{padding-top:32px}
 .rdg .cmp thead{display:none}.rdg .cmp,.rdg .cmp tbody,.rdg .cmp tr,.rdg .cmp td{display:block;width:auto}
 .rdg .cmp tr{padding:14px 0;border-bottom:1px solid var(--line)}.rdg .cmp td{border:0;padding:3px 0}
 .rdg .cmp td:first-child{width:auto;font-size:16px;margin-bottom:4px}
 .rdg .cmp td[data-label]:not(:first-child)::before{content:attr(data-label);display:block;font-size:11.5px;letter-spacing:.08em;
  text-transform:uppercase;color:var(--mut);font-weight:600}}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;max-width:none!important;margin:16px 0}
.two .it{padding:20px;border:1px solid var(--line);border-radius:14px;background:rgba(255,255,255,.02)}
.two .it b{display:block;color:#fff;margin-bottom:6px}
.ticks{list-style:none;padding:0;columns:2;column-gap:28px}.ticks li{break-inside:avoid;padding-left:26px;position:relative;margin:8px 0}
.ticks li::before{content:"";position:absolute;left:2px;top:.55em;width:10px;height:6px;border-left:2px solid #4ade80;border-bottom:2px solid #4ade80;transform:rotate(-45deg)}
.convo{display:flex;flex-direction:column;gap:10px;padding:20px;border:1px solid var(--line);border-radius:16px;background:#0a1129;max-width:640px!important}
.convo p{margin:0;padding:10px 14px;border-radius:14px;max-width:85%;font-size:15px;line-height:1.5}
.convo .c{align-self:flex-end;background:#2563eb;color:#fff;border-bottom-right-radius:4px}
.convo .a{align-self:flex-start;background:rgba(255,255,255,.06);color:var(--ink);border-bottom-left-radius:4px}
.steps{counter-reset:s;list-style:none;padding:0}.steps li{counter-increment:s;padding-left:46px;position:relative;margin:14px 0}
.steps li::before{content:counter(s);position:absolute;left:0;top:0;width:30px;height:30px;border-radius:50%;background:rgba(59,130,246,.18);color:#7fb0ff;display:grid;place-items:center;font-weight:700;font-size:14px}
.steps b{color:#fff}
details{border-bottom:1px solid var(--line);padding:14px 0}details summary{cursor:pointer;color:#fff;font-weight:600;list-style:none}
details summary::-webkit-details-marker{display:none}details summary::after{content:"+";float:right;color:var(--mut)}details[open] summary::after{content:"–"}
details p{margin:10px 0 0}
.ctab{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;padding:clamp(22px,3vw,34px);border-radius:20px;
 border:1px solid rgba(96,165,250,.3);background:radial-gradient(600px 200px at 0 0,rgba(59,130,246,.18),transparent),#0a1129}
.ctab h2{margin:0 0 6px;color:#fff;font-size:24px}.ctab p{margin:0;color:var(--ink2)}.ctab .btn{font-size:15px;padding:12px 22px}
.cmp{width:100%;max-width:none!important}.cmp td:first-child{color:#fff;font-weight:600;width:22%}
.related h2{font-size:14px;letter-spacing:.12em;text-transform:uppercase;color:var(--mut);margin:0 0 12px}
.related .cards{margin-top:0}
.meta{color:var(--mut);font-size:14.5px;margin:0}
@media (max-width:700px){.ticks{columns:1}.convo p{max-width:95%}}
"""


CORE_PILLAR_SLUGS = {
    "what-is-an-ai-receptionist", "best-ai-receptionist-small-business", "ai-receptionist-cost",
    "ai-receptionist-comparison-2026", "cheapest-vs-best-value-ai-receptionist",
    "ai-powered-receptionist-guide", "ai-receptionist-software-for-small-business",
    "ai-receptionist-roi-calculator-guide", "keep-your-business-number-ai-receptionist",
    "ai-receptionist-features", "ai-receptionist-glossary",
}

