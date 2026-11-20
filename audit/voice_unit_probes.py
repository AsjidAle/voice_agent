import sys,asyncio,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.voice.call import Call, Segmenter, EnergyStream
class WS:
 async def send_json(self,m):pass
async def main():
 c=Call(WS(),{'_id':'audit','region':'uk'},{'_id':'audit'})
 results=[]
 for value in ['[]','null','1','"hello"']:
  try:
   await c.on_text(Segmenter(EnergyStream()),value); error=None
  except Exception as e:error=type(e).__name__
  results.append({'json_frame':value,'error':error})
 results.append({'utterance_queue_maxsize':c.utterances.maxsize,'max_call_s':c.max_s})
 print(json.dumps(results,indent=2))
 Path('audit/voice/unit-results.json').write_text(json.dumps(results,indent=2))
asyncio.run(main())
