import asyncio,json,pathlib,urllib.parse,time,httpx,websockets
root=pathlib.Path(__file__).resolve().parents[3]
async def main():
 key=json.loads((root/'data/cache/landing.json').read_text())['demo_key'];out=[]
 async with httpx.AsyncClient(base_url='http://localhost:3200',headers={'Origin':'http://localhost:3200'}) as c:
  cfg=(await c.get(f'/api/widget/{key}/config')).json()
  url='ws://localhost:3200/api/widget/'+key+'/call?'+urllib.parse.urlencode({'session':cfg['session'],'visitor_id':'audit-recheck-malformed'})
  async with websockets.connect(url,origin='http://localhost:3200') as ws:
   out.append(json.loads(await ws.recv()));start=time.monotonic()
   for _ in range(20):await ws.send('[]')
   try:
    while True:out.append(json.loads(await asyncio.wait_for(ws.recv(),10)))
   except websockets.exceptions.ConnectionClosed as e:out.append({'close_code':e.code,'elapsed_s':round(time.monotonic()-start,3)})
  async with websockets.connect(url,origin='http://localhost:3200') as ws:
   out.append({'subsequent_connection':json.loads(await ws.recv())});await ws.send('{"type":"hangup"}')
 (root/'audit/recheck/voice/control-ws.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
asyncio.run(main())
