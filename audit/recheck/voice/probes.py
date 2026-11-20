import asyncio,sys,json,tempfile,io,datetime
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[3];sys.path.insert(0,str(root))
from app.voice import call,tts,twilio
from app import security
import numpy as np,soundfile as sf
out={}
class WS:
 async def send_json(self,m):pass
async def main():
 c=call.Call(WS(),{'_id':'audit','region':'uk'},{'_id':'audit'})
 errors=[]
 for value in ['[]','null','1','"hello"','{"type":5}']*4:
  try:await c.on_text(call.Segmenter(call.EnergyStream()),value)
  except Exception as e:errors.append(type(e).__name__)
 out['V01']={'errors':errors,'bad_frames':c.bad_frames,'end_reason':c.end_reason}
 c=call.Call(WS(),{'_id':'audit'},{'_id':'audit'})
 for _ in range(210):c.over_pace(65536)
 out['V02']={'queue_maxsize':c.utterances.maxsize,'dropped':c.dropped,'end_reason':c.end_reason}
 # Slow speculative work across ended utterances: no STT runs, task only sleeps.
 c=call.Call(WS(),{'_id':'audit'},{'_id':'audit'})
 tasks=[]
 async def slow(pcm):
  tasks.append(asyncio.current_task());await asyncio.sleep(60)
 c.transcribe=slow
 class Seg:
  def __init__(self):self.i=0
  def feed(self,*a):
   self.i+=1
   return [('pause',np.zeros(1))] if self.i%2 else [('end',np.zeros(1),500,False)]
 seg=Seg()
 for _ in range(6):await c.on_audio(seg,b'\0\0');await asyncio.sleep(0)
 out['V02']['simultaneous_speculative_jobs']=len(tasks)
 for t in tasks:t.cancel()
 now=datetime.datetime.now(datetime.timezone.utc)
 class Leases:
  def find_one(self,*a):return {'v':1,'leases':[{'id':'old','started_at':now-datetime.timedelta(seconds=31),'ends_by':now+datetime.timedelta(seconds=29),'expires_at':now+datetime.timedelta(seconds=149)}]}
  def update_one(self,*a,**k):return type('R',(),{'modified_count':1,'upserted_id':None})()
 with patch.object(security.db,'call_leases',Leases()),patch.object(security.db,'now',lambda:now),patch.object(security,'settings',lambda t:{'calls_at_once':2}),patch.object(security,'call_minutes_left',lambda t:1):
  out['V03']={'budget_seconds':60,'first_reserved_seconds':60,'elapsed_seconds':31,'second_reservation':security.reserve_call({'_id':'audit'},'second',900)}
 with tempfile.TemporaryDirectory() as d,patch.object(tts,'MEDIA_DIR',Path(d)/'public'),patch.object(tts,'PRIVATE_DIR',Path(d)/'private'),patch.object(tts,'_master',lambda:b'audit-only-key'):
  def synth(*args):
   b=io.BytesIO();sf.write(b,np.zeros(240),24000,format='WAV',subtype='PCM_16');return b.getvalue()
  with patch.object(tts,'synthesize',synth):
   txt='Hello Alice.'
   url=tts.save_private({'_id':'audit','public_key':'audit'},'conv','af_heart',txt)
   out['S05']={'classified_personal':tts.is_personal(txt,{'name':'Alice'}),'public_sentence_exists':tts.media_path('audit','af_heart',txt).exists(),'private_link':url.split('?')[0]}
 out['V04']={'receiver_assigns_self_segmenter':'segmenter = self.segmenter =' in __import__('inspect').getsource(twilio.PhoneCall.receiver)}
 print(json.dumps(out,indent=2));(root/'audit/recheck/voice/probes.json').write_text(json.dumps(out,indent=2))
asyncio.run(main())
