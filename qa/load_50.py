"""50 independent rooms, real HTTP uploads and PaddleOCR on a disposable local database.
Run from backend. Set DATABASE_URL to a fresh migrated localhost streamgear_load database.
Start the matching API on localhost:18083. Never point this at a live deployment.
"""
import asyncio
import os
import re
import csv
import json
from mobile_load_workflow import verify_workflows
import time
import uuid
from collections import Counter
from pathlib import Path
import sys

import httpx
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.db.models.room import Room
from app.db.models.stocktake import Stocktake
from app.services import batch_service, claim_service
from app.schemas.claim import ClaimSubmitBody


def setup():
    url = make_url(get_settings().DATABASE_URL)
    if url.host != '127.0.0.1' or not re.fullmatch(r'streamgear_load[0-9]*', url.database or ''):
        raise RuntimeError('Requires a dedicated local streamgear_load database')
    with SessionLocal() as db:
        if db.query(Stocktake).first():
            raise RuntimeError('Use an empty load-test database')
        batch = batch_service.create_full_zone_today(db, 'load-test')
        ids = [r.room_id for r in db.query(Room).order_by(Room.room_id).limit(50)]
        assert len(ids) == 50
        for i, room in enumerate(ids):
            claim_service.submit_claims(db, ClaimSubmitBody(batch_id=batch.batch_id, claimer_name=f'tester{i}', room_ids=[room]))
        return batch.batch_id, ids


async def run():
    fixtures = list(csv.DictReader((ROOT / 'qa/recognition_ground_truth.csv').read_text(encoding='utf-8-sig').splitlines()))

    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{int(os.getenv('STREAMGEAR_TEST_PORT', '18083'))}/api/v1/", timeout=160, trust_env=False) as c:
        assert (await c.get('health')).json()['data']['engine_ready']
        batch, rooms = setup()
        async def phase(kind):
            async def one(i):
                fixture = fixtures[i % len(fixtures)]
                data = dict(batch_id=str(batch), room_id=str(rooms[i]), photographer_role='tech', photographer_name=f'tester{i}')
                if kind == 'no-code':
                    data.update(asset_type='采集卡', asset_name='压测设备', request_id=str(uuid.uuid4()))
                photo = (ROOT / 'samples' / fixture['file']).read_bytes()
                t = time.monotonic()
                path = 'recognition/upload' if kind == 'recognition' else 'records/no-code'
                r = await c.post(path, data=data, files={'file': ('device.jpg', photo, 'image/jpeg')})
                doc = r.json(); result = doc.get('data') or {}; rec = result.get('recognition') or {}
                return time.monotonic()-t, str(doc['code']), result.get('branch'), rec.get('asset_no'), fixture['expected_asset_no']
            started = time.monotonic()
            rows = await asyncio.gather(*(one(i) for i in range(50)))
            times = sorted(r[0] for r in rows)
            print(json.dumps(dict(kind=kind, users=50, seconds=round(time.monotonic()-started,2), codes=dict(Counter(r[1] for r in rows)), p50=round(times[24],2), p95=round(times[47],2), max=round(times[-1],2), branches=dict(Counter(r[2] for r in rows if r[2])), wrong_green=sum(r[2]=='green' and r[3]!=r[4] for r in rows))),flush=True)
            assert all(r[1]=='0' for r in rows)
            assert not any(r[2]=='green' and r[3]!=r[4] for r in rows)
        await phase('recognition')
        await verify_workflows(c.base_url, batch, rooms, (ROOT / 'samples' / fixtures[0]['file']).read_bytes())
        from app.db.models.host_photo import HostPhoto
        from app.db.models.device_record import DeviceRecord
        with SessionLocal() as db:
            assert db.query(HostPhoto).count() == 50
            assert db.query(DeviceRecord).filter_by(status='no_code').count() == 50

if __name__ == '__main__':
    asyncio.run(run())
