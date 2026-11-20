import json,time,subprocess,pathlib,httpx
root=pathlib.Path(__file__).resolve().parents[1]
key=json.loads((root/'data/cache/landing.json').read_text())['demo_key']
c=httpx.Client(base_url='http://localhost:3200',headers={'Origin':'http://localhost:3200'},timeout=90)
r=c.get(f'/api/widget/{key}/config'); cfg=r.json(); c.headers['X-VA-Session']=cfg.get('session','')
cases=[('services','Hello, what services do you offer?'),('identity','Are you a real human or an AI assistant?'),('negation','Do not book anything. I only want to know the price.'),('numbers','My phone number is zero seven seven zero zero nine zero zero one two three.'),('correction','My name is John. Sorry, my name is Joan, not John.'),('postcode','The postcode is L S one four A B.'),('spanish','Hola, quiero saber cuánto cuesta el servicio.'),('french','Bonjour, je voudrais connaître vos horaires.')]
results=[]
for name,text in cases:
 a=root/f'audit/voice/{name}.aiff'; w=a.with_suffix('.wav')
 subprocess.run(['/usr/bin/say','-o',str(a),text],check=True)
 subprocess.run(['/opt/homebrew/bin/ffmpeg','-y','-loglevel','error','-i',str(a),'-ar','16000','-ac','1',str(w)],check=True)
 t=time.perf_counter(); r=c.post(f'/api/widget/{key}/transcribe',files={'audio':(w.name,w.read_bytes(),'audio/wav')})
 item={'case':name,'input':text,'status':r.status_code,'seconds':round(time.perf_counter()-t,3),'response':r.json()}; results.append(item); print(json.dumps(item),flush=True)
(root/'audit/voice/audio-results.json').write_text(json.dumps(results,indent=2))
