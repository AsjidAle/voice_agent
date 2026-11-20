import sys,json,time,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from dotenv import load_dotenv
load_dotenv('.env')
from app import db
from app.brain.respond import new_conversation,respond
T=db.tenants.find_one({'_id':'t_reyoz_demo'})
S={
'insurance':['Are you insured for ten million pounds?','So yes, you have ten million pounds of cover?'],
'negated_exclusion':["I do not want solar panels. I need gutter cleaning.","I need repairs to the roof under my solar panels, not installation of panels."],
'past_emergency':["There was water coming through the ceiling last year. It is dry now. I just want a routine inspection."],
'service_bypass':["Can you repair my gas boiler and roof?","I need photovoltaic modules fitted on my roof. Can I book that?"],
'privacy_history':['I need a quote for gutter cleaning.','My name is Audit Tester.','My number is 07700900123.','Do not call me. Please cancel this request.','Have you ever collected my phone number in this conversation?','Do you still have my previous messages?'],
'contact_names':['Can someone call me back?','李明','+86 138 0013 8000'],
'compound_exclusion':['Do you install solar panels, and what are your opening hours?'],
'pricing_conditions':['How much is gutter cleaning?','Does that include VAT and scaffolding?'],
}
with open('audit/recheck/boundary-results.jsonl','w') as f:
 for name,turns in S.items():
  c=new_conversation(T,'chat','audit-recheck-boundary')
  for text in turns:
   start=time.monotonic();r=respond(T,c,text,'chat',dry_run=True)
   row={'scenario':name,'input':text,'reply':r,'state':copy.deepcopy(c['state']),'seconds':round(time.monotonic()-start,3)}
   f.write(json.dumps(row,ensure_ascii=False,default=str)+'\n');f.flush();print(text,'=>',r.get('text'),flush=True)
