import asyncio
import json
import pathlib
import sys
import time
import urllib.parse
root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

import httpx
import websockets
from app import db, security

TID = 't_gS0wHtZOXqWj'
KEY = 'pk_YDWb07WqWg5Dzra3utVNt3Og'

async def main():
    results = {}
    
    # 1. Ensure calls_at_once is 1
    old_tenant = db.tenants.find_one({'_id': TID})
    old_sec = old_tenant.get('security') or {}
    db.tenants.update_one({'_id': TID}, {'$set': {'security.calls_at_once': 1}})
    print(f"[SEC-06 Test] Set {TID} calls_at_once = 1")
    
    async with httpx.AsyncClient(base_url='http://localhost:3200', headers={'Origin': 'http://localhost:3200'}, timeout=30) as c:
        # Fetch configurations
        cfg1 = (await c.get(f'/api/widget/{KEY}/config')).json()
        cfg2 = (await c.get(f'/api/widget/{KEY}/config')).json()
        
        url1 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': cfg1['session'], 'visitor_id': 'vis_seq_1'})
        url2 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': cfg2['session'], 'visitor_id': 'vis_seq_2'})
        
        # --- TEST A: Sequential Connection (Baseline) ---
        print("\n--- Running Test A: Sequential Enforcement ---")
        seq_res = {}
        headers1 = {'X-Forwarded-For': '198.51.100.11'}
        headers2 = {'X-Forwarded-For': '198.51.100.12'}
        
        async with websockets.connect(url1, origin='http://localhost:3200', additional_headers=headers1) as ws1:
            msg1 = json.loads(await ws1.recv())
            seq_res['client1'] = msg1
            print("  Client 1 connected, received:", msg1.get('type'))
            
            # Client 2 attempts while Client 1 is active
            async with websockets.connect(url2, origin='http://localhost:3200', additional_headers=headers2) as ws2:
                msg2 = json.loads(await ws2.recv())
                seq_res['client2'] = msg2
                print("  Client 2 response:", msg2)
                try:
                    await ws2.recv()
                except websockets.exceptions.ConnectionClosed as e:
                    seq_res['client2_close_code'] = e.code
                    print(f"  Client 2 closed with code: {e.code}")
            await ws1.send(json.dumps({'type': 'hangup'}))
        
        results['sequential_test'] = seq_res
        
        # Wait a moment for slots to clear
        await asyncio.sleep(0.5)
        
        # --- TEST B: Concurrent Connections (Race Condition) ---
        print("\n--- Running Test B: Concurrent Connection Race (SEC-06) ---")
        race_trials = []
        for trial in range(3):
            # Refresh configs to get fresh sessions
            c1 = (await c.get(f'/api/widget/{KEY}/config')).json()
            c2 = (await c.get(f'/api/widget/{KEY}/config')).json()
            u1 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': c1['session'], 'visitor_id': f'vis_race_1_{trial}'})
            u2 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': c2['session'], 'visitor_id': f'vis_race_2_{trial}'})
            
            h1 = {'X-Forwarded-For': f'198.51.100.{20 + trial*2}'}
            h2 = {'X-Forwarded-For': f'198.51.100.{21 + trial*2}'}
            
            out1, out2 = {}, {}
            start_barrier = asyncio.Event()
            
            async def connect_client(cid, url, headers, out):
                await start_barrier.wait()
                try:
                    async with websockets.connect(url, origin='http://localhost:3200', additional_headers=headers) as ws:
                        msg = json.loads(await ws.recv())
                        out['status'] = 'ready' if msg.get('type') == 'ready' else msg.get('type')
                        out['msg'] = msg
                        out['connected_at'] = time.time()
                        # hold slot for 0.5s so both are concurrently open
                        await asyncio.sleep(0.5)
                        if out['status'] == 'ready':
                            await ws.send(json.dumps({'type': 'hangup'}))
                except websockets.exceptions.ConnectionClosed as e:
                    out['status'] = 'closed'
                    out['code'] = e.code
                    out['reason'] = e.reason
                except Exception as e:
                    out['status'] = 'error'
                    out['error'] = str(e)

            t1 = asyncio.create_task(connect_client(1, u1, h1, out1))
            t2 = asyncio.create_task(connect_client(2, u2, h2, out2))
            start_barrier.set()
            await asyncio.gather(t1, t2)
            
            trial_summary = {
                'trial': trial + 1,
                'client1': out1,
                'client2': out2,
                'both_ready': (out1.get('status') == 'ready' and out2.get('status') == 'ready')
            }
            race_trials.append(trial_summary)
            print(f"  Trial {trial+1}: Client 1={out1.get('status')}, Client 2={out2.get('status')}, Both Ready={trial_summary['both_ready']}")
            await asyncio.sleep(0.8)

        results['race_trials'] = race_trials
        
        # --- TEST C: Cross-Tenant Isolation ---
        print("\n--- Running Test C: Cross-Tenant Isolation ---")
        demo_key = json.loads((root / 'data/cache/landing.json').read_text())['demo_key']
        demo_cfg = (await c.get(f'/api/widget/{demo_key}/config')).json()
        demo_url = f"ws://localhost:3200/api/widget/{demo_key}/call?" + urllib.parse.urlencode({'session': demo_cfg['session'], 'visitor_id': 'cross_tenant_1'})
        
        h_demo = {'X-Forwarded-For': '198.51.100.50'}
        h_t2 = {'X-Forwarded-For': '198.51.100.51'}
        h_t3 = {'X-Forwarded-For': '198.51.100.52'}
        
        iso_res = {}
        async with websockets.connect(demo_url, origin='http://localhost:3200', additional_headers=h_demo) as ws_demo:
            msg_d = json.loads(await ws_demo.recv())
            iso_res['tenant_demo'] = {'status': 'connected', 'msg': msg_d}
            print("  Tenant 1 (Hartley Roofing) connected:", msg_d.get('type'))
            
            # Tenant 2 (USA Roofing) connects
            c_t2 = (await c.get(f'/api/widget/{KEY}/config')).json()
            u_t2 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': c_t2['session'], 'visitor_id': 'cross_tenant_2'})
            async with websockets.connect(u_t2, origin='http://localhost:3200', additional_headers=h_t2) as ws_t2:
                msg_t2 = json.loads(await ws_t2.recv())
                iso_res['tenant_2'] = {'status': 'connected', 'msg': msg_t2}
                print("  Tenant 2 (USA Roofing) connected:", msg_t2.get('type'))
                
                # Now a 3rd call attempts when CALL_SLOTS (2) is reached
                c_t3 = (await c.get(f'/api/widget/{KEY}/config')).json()
                u_t3 = f"ws://localhost:3200/api/widget/{KEY}/call?" + urllib.parse.urlencode({'session': c_t3['session'], 'visitor_id': 'cross_tenant_3'})
                async with websockets.connect(u_t3, origin='http://localhost:3200', additional_headers=h_t3) as ws_t3:
                    msg_t3 = json.loads(await ws_t3.recv())
                    iso_res['call_3_at_limit'] = {'status': msg_t3.get('type'), 'msg': msg_t3}
                    print("  Call 3 at CALL_SLOTS limit received:", msg_t3)
                
                await ws_t2.send(json.dumps({'type': 'hangup'}))
            await ws_demo.send(json.dumps({'type': 'hangup'}))

        results['isolation_test'] = iso_res

    # Restore
    db.tenants.update_one({'_id': TID}, {'$set': {'security': old_sec}})
    print(f"\n[SEC-06 Test] Restored {TID} security settings.")
    
    with open('audit/voice/sec06-concurrency-results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("Saved audit/voice/sec06-concurrency-results.json")

if __name__ == '__main__':
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    asyncio.run(main())
