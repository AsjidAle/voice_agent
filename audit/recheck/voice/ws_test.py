import asyncio,json,time,pathlib,wave,urllib.parse, httpx,websockets
root=pathlib.Path(__file__).resolve().parents[3]
async def main():
 key=json.loads((root/'data/cache/landing.json').read_text())['demo_key']
 async with httpx.AsyncClient(base_url='http://localhost:3200',headers={'Origin':'http://localhost:3200'},timeout=30) as c:
  cfg=(await c.get(f'/api/widget/{key}/config')).json()
  url='ws://localhost:3200/api/widget/'+key+'/call?'+urllib.parse.urlencode({'session':cfg['session'],'visitor_id':'audit-recheck-voice-20261120'})
  records=[]; start=time.monotonic(); answered=asyncio.Event(); greeting=asyncio.Event()
  async with websockets.connect(url,origin='http://localhost:3200') as ws:
   async def receiver():
    async for raw in ws:
     m=json.loads(raw); m['at_s']=round(time.monotonic()-start,3); records.append(m); print(json.dumps(m),flush=True)
     if m['type']=='audio':
      r=await c.get(m['url']); records.append({'type':'audio_fetch','status':r.status_code,'bytes':len(r.content)})
      await ws.send(json.dumps({'type':'played','id':m['id']}))
      greeting.set()
      if any(x['type']=='user' for x in records): answered.set()
   task=asyncio.create_task(receiver())
   await asyncio.wait_for(greeting.wait(),30)
   # Real-time PCM streaming with a silent warmup and tail; playback ACKs are immediate, so no echo test.
   with wave.open(str(root/'audit/voice/services.wav')) as w:pcm=b'\0'*32000+w.readframes(w.getnframes())+b'\0'*32000
   for pos in range(0,len(pcm),1280):
    await ws.send(pcm[pos:pos+1280]); await asyncio.sleep(.04)
   await asyncio.wait_for(answered.wait(),90)
   await ws.send(json.dumps({'type':'hangup'})); await asyncio.sleep(.3); task.cancel()
  (root/'audit/recheck/voice/ws-results.json').write_text(json.dumps(records,indent=2))
asyncio.run(main())
