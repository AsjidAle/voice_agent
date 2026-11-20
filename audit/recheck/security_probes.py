"""Isolated current-source probes. No app imports, model loads, network or database access."""
import ast, re, json, ipaddress, logging
from pathlib import Path
from types import SimpleNamespace as NS
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
import httpx, httpcore
results={}
def extract(file,names,ns):
 tree=ast.parse(Path(file).read_text()); nodes=[]
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name in names:
   n.decorator_list=[]; nodes.append(n)
  elif isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets):nodes.append(n)
 exec(compile(ast.Module(body=nodes,type_ignores=[]),file,'exec'),ns)
ns={'re':re};extract('app/auth.py',{'ROLE_RULES','_DEFAULT_ROLE','needed_role'},ns)
results['role_profile_review']=ns['needed_role']('POST','/api/admin/profile/review/phone')
ns={'re':re};extract('app/voice/tts.py',{'_EMAILISH','_PERSONALISH','is_personal'},ns)
sentence="I've got your name as Alice."
results['private_audio_sentence']={'outer_personal':ns['is_personal'](sentence,{'name':'Alice'}),'inner_personal':ns['is_personal'](sentence),'inner_personalish':bool(ns['_PERSONALISH'].search(sentence)),'public_sentence_cache_branch':not(ns['is_personal'](sentence) or ns['_PERSONALISH'].search(sentence))}
ns={'ipaddress':ipaddress,'config':NS(TRUST_PROXY=True,CLIENT_IP_HEADER='',TRUSTED_PROXIES=[])};extract('app/security.py',{'_trusted_proxy','client_ip'},ns)
results['untrusted_peer_spoof']=ns['client_ip'](NS(client=NS(host='8.8.8.8'),headers={'x-forwarded-for':'1.1.1.1'}))
results['appended_real_ip']=ns['client_ip'](NS(client=NS(host='10.0.0.1'),headers={'x-forwarded-for':'1.1.1.1, 8.8.8.8'}))
ns={'config':NS(ALLOW_PRIVATE_FETCH=False),'httpx':httpx,'ipaddress':ipaddress};extract('app/security.py',{'_PinnedBackend','_public_ip'},ns)
seen=[]
b=ns['_PinnedBackend']();b._inner=NS(connect_tcp=lambda host,*a:seen.append(host) or 'synthetic-stream')
ns['_resolve']=lambda host,port:[(None,None,None,None,('8.8.8.8',port))]
b.connect_tcp('controlled.example',443);results['pinned_destination']=seen[:]
ns['_resolve']=lambda host,port:[(None,None,None,None,('127.0.0.1',port))]
try:b.connect_tcp('controlled.example',443);results['private_destination_rejected']=False
except httpcore.ConnectError:results['private_destination_rejected']=True
ns={'re':re,'datetime':datetime,'timedelta':timedelta,'timezone':timezone,'ZoneInfo':ZoneInfo,'EXPAND_DAYS':180,'log':logging.getLogger('probe')}
extract('app/booking.py',{'parse_ics','_ics_lines','_occurrences','_is_date','_ics_duration','_ics_time'},ns)
start=datetime(2027,1,1,tzinfo=timezone.utc);end=datetime(2027,1,8,tzinfo=timezone.utc)
ics='BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:example\nDTSTART;TZID=America/New_York:20270104T090000\nDTEND;TZID=America/New_York:20270104T100000\nRRULE:FREQ=DAILY;COUNT=2\nEND:VEVENT\nEND:VCALENDAR'
results['calendar_cross_zone']={'actual':[(a.isoformat(),b.isoformat()) for a,b in ns['parse_ics'](ics,timezone.utc,start,end)],'expected_first':'2027-01-04T14:00:00+00:00'}
results['calendar_invalid_document']=ns['parse_ics']('<html>Login required</html>',timezone.utc,start,end)
results['calendar_recurring_count']=len(ns['parse_ics'](ics,timezone.utc,start,end))
print(json.dumps(results,indent=2));Path('audit/recheck/security-probes.json').write_text(json.dumps(results,indent=2)+'\n')
# Atomic webhook-claim probe, using a locked in-memory stand-in for MongoDB uniqueness.
import threading, copy
from pymongo.errors import DuplicateKeyError
class Receipts:
 def __init__(self):self.docs={};self.lock=threading.Lock()
 def insert_one(self,d):
  with self.lock:
   if d['_id'] in self.docs:raise DuplicateKeyError('synthetic')
   self.docs[d['_id']]=copy.deepcopy(d)
 def update_one(self,q,u,**kw):
  with self.lock:
   d=self.docs.get(q['_id']); match=d is not None
   for k,v in q.items():
    if isinstance(v,dict) and '$lt' in v:match=match and d.get(k)<v['$lt']
    elif k!='_id':match=match and d.get(k)==v
   if match:d.update(u.get('$set',{}))
   return NS(modified_count=int(bool(match)))
 def find_one(self,q,*a):
  with self.lock:return copy.deepcopy(self.docs.get(q['_id']))
 def delete_one(self,q):
  with self.lock:self.docs.pop(q['_id'],None)
receipts=Receipts();ns={'db':NS(now=lambda:datetime.now(timezone.utc)),'store':NS(webhook_events=receipts),'timedelta':timedelta}
extract('app/billing/service.py',{'_claim','CLAIM_STALE_S'},ns)
barrier=threading.Barrier(10);claims=[]
def claim():barrier.wait();claims.append(ns['_claim']('synthetic:one',{}))
ts=[threading.Thread(target=claim) for _ in range(10)]
for t in ts:t.start()
for t in ts:t.join()
results['concurrent_webhook_claims']={v:claims.count(v) for v in set(claims)}
# Linux-like case-sensitive TZID lookup, keeping all other actual parser code unchanged.
ns={'re':re,'datetime':datetime,'timedelta':timedelta,'timezone':timezone,'EXPAND_DAYS':180,'log':logging.getLogger('probe')}
def strict_zone(key):
 if key != 'America/New_York':raise KeyError(key)
 return ZoneInfo(key)
ns['ZoneInfo']=strict_zone
extract('app/booking.py',{'parse_ics','_ics_lines','_occurrences','_is_date','_ics_duration','_ics_time'},ns)
results['calendar_case_sensitive_zone_actual']=[a.isoformat() for a,b in ns['parse_ics'](ics,timezone.utc,start,end)]
print(json.dumps({k:results[k] for k in ['concurrent_webhook_claims','calendar_case_sensitive_zone_actual']},indent=2))
Path('audit/recheck/security-probes.json').write_text(json.dumps(results,indent=2)+'\n')
