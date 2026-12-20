"""Overview conversation metrics exclude voice and call channels. Uses a disposable database."""
import os
import sys
import tempfile
from datetime import timedelta
from uuid import uuid4

os.environ['MONGO_DB'] = 'va_test_overview_chat_' + uuid4().hex
scratch = tempfile.TemporaryDirectory(prefix='va-test-overview-chat-')
os.environ.update(VOICE_WARM='0', DEMO_ENABLED='0', DATA_DIR=scratch.name)
sys.path.insert(0, os.getcwd())

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.models import db  # noqa: E402
from app.services.tenants import new_tenant  # noqa: E402


def conversation(key, tenant_id, channel, at, outcome='answered', paths=('answer',)):
    return {'_id': key, 'tenant_id': tenant_id, 'channel': channel, 'created_at': at, 'updated_at': at,
            'outcome': outcome, 'messages': [{'role': 'agent', 'path': path, 'at': at} for path in paths]}


try:
    tenant, token = new_tenant('Overview test', '', [], 'uk')
    db.tenants.insert_one(tenant)
    client = TestClient(app)
    today = db.now().replace(hour=0, minute=0, second=0, microsecond=0)
    for days in (7, 30):
        db.conversations.delete_many({})
        at = today - timedelta(days=1) + timedelta(hours=10)
        db.conversations.insert_many([
            conversation('chat-answer', tenant['_id'], 'chat', at),
            conversation('chat-lead', tenant['_id'], 'chat', at, 'lead', ('fallback',)),
            conversation('chat-previous', tenant['_id'], 'chat', today - timedelta(days=days + 1)),
            conversation('chat-too-old', tenant['_id'], 'chat', today - timedelta(days=2 * days + 1)),
            conversation('chat-other-tenant', 'other', 'chat', at),
            *[conversation(channel, tenant['_id'], channel, at, 'forwarded', ('fallback',) * 3)
              for channel in ('voice', 'web_call', 'phone', 'phone_bridge', 'unknown')],
        ])
        response = client.get(f'/api/admin/overview?days={days}&tz=Asia%2FKarachi',
                              headers={'Authorization': 'Bearer ' + token})
        assert response.status_code == 200, response.text
        data = response.json()['data']
        assert data['kpis']['conversations'] == {'value': 2, 'previous': 1}, data['kpis']
        assert len(data['series']) == days
        assert sum(day['conversations'] for day in data['series']) == 2
        assert data['kpis']['answer_rate'] == {'value': 50, 'replies': 2}
        parts = data['breakdowns']
        assert sum(item['n'] for item in parts['channels']) == 2
        assert all(item['n'] == (2 if item['key'] == 'chat' else 0) for item in parts['channels'])
        assert sum(item['n'] for item in parts['outcomes']) == 2
        assert next(item['n'] for item in parts['outcomes'] if item['key'] == 'forwarded') == 0
        assert parts['hours'][15] == 2 and sum(parts['hours']) == 2
        assert sum(parts['weekdays']) == 2
        assert db.conversations.count_documents({}) == 10
        print(f'PASS {days}-day Overview: chat-only count, trend, series, replies, breakdowns, and busy times')
    db.conversations.delete_many({})
    empty = client.get('/api/admin/overview', headers={'Authorization': 'Bearer ' + token}).json()['data']
    assert empty['kpis']['conversations']['value'] == 0
    assert empty['kpis']['answer_rate']['value'] is None
    print('PASS empty Overview metrics')
finally:
    db._client.drop_database(os.environ['MONGO_DB'])
    db._client.close()
    scratch.cleanup()
