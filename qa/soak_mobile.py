"""Repeat a 50-user mixed workload against the dedicated localhost load-test instance."""
import argparse
import asyncio
import csv
from datetime import datetime, timezone
import io
import json
import time
import uuid
from pathlib import Path

import httpx
from openpyxl import load_workbook
from load_50 import ROOT, SessionLocal, get_settings, make_url
from app.db.models.room_claim import RoomClaim
from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto


async def run(port, deadline, interval, report):
    db_url = make_url(get_settings().DATABASE_URL)
    if db_url.host != '127.0.0.1' or not (db_url.database or '').startswith('streamgear_load'):
        raise ValueError('Use a dedicated localhost load-test database')
    with SessionLocal() as db:
        claims = sorted(db.query(RoomClaim).all(), key=lambda c: c.room_id)
        assert len(claims) == 50 and all(c.claimer_name == f'tester{i}' for i,c in enumerate(claims))
        hosts_before = db.query(HostPhoto).count()
    fixtures = list(csv.DictReader((ROOT/'qa/recognition_ground_truth.csv').read_text(encoding='utf-8-sig').splitlines()))
    base = httpx.URL(f'http://127.0.0.1:{port}/api/v1/')
    started = time.time()
    wave = 0
    expected_hosts = 0
    def log(**row):
        with report.open('a', encoding='utf-8') as f:
            print(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(), **row)),file=f,flush=True)
    log(event='start', deadline=deadline, interval=interval)
    while time.time() < deadline:
        t = time.monotonic()
        async with httpx.AsyncClient(base_url=base,timeout=165,trust_env=False) as client:
            async def one(i):
                c = claims[i]; fixture=fixtures[i%len(fixtures)]
                form=dict(batch_id=c.batch_id,room_id=c.room_id,photographer_role='tech',photographer_name=c.claimer_name)
                file=('device.jpg',(ROOT/'samples'/fixture['file']).read_bytes(),'image/jpeg')
                kind=(i+wave)%5
                if kind in (0,1):
                    r=await client.post('recognition/upload',data=form,files={'file':file})
                    doc=r.json(); assert doc['code'] in (0,4090), doc['code']
                    if doc['code']==0 and doc['data']['branch']=='green':
                        assert doc['data']['recognition']['asset_no']==fixture['expected_asset_no']
                elif kind==2:
                    token=uuid.uuid5(uuid.NAMESPACE_URL,f'streamgear-soak/{c.batch_id}/{c.room_id}')
                    r=await client.post('records/no-code',data=dict(**form,request_id=str(token),asset_name='耐久测试',asset_type='采集卡'),files={'file':file})
                    assert r.json()['code']==0
                elif kind==3:
                    r=await client.post('host-photos/upload',data=form,files={'file':file});assert r.json()['code']==0
                    photo=await client.get(base.join(r.json()['data']['photo_url']));photo.raise_for_status();assert photo.content.startswith(b'\xff\xd8')
                else:
                    r=await client.post(f'rooms/{c.room_id}/submit',json=dict(**form,force=True));assert r.json()['code']==0
                    r=await client.get(base.join(r.json()['data']['export_path']));r.raise_for_status()
                    wb=load_workbook(io.BytesIO(r.content));assert wb.active.title=='盘点表' and wb.active._images;wb.close()
            await asyncio.gather(*(one(i) for i in range(50)))
        expected_hosts+=10
        with SessionLocal() as db:
            assert db.query(HostPhoto).count()==hosts_before+expected_hosts
            no_code = db.query(DeviceRecord).filter_by(asset_name='耐久测试').count()
            assert no_code==min(50,(wave+1)*10)
        wave+=1
        log(event='wave',wave=wave,users=50,seconds=round(time.monotonic()-t,2),new_hosts=expected_hosts,unique_no_code=no_code)
        await asyncio.sleep(max(0,min(started+interval*wave,deadline)-time.time()))
    log(event='complete',waves=wave)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,required=True);parser.add_argument('--until',type=float,required=True);parser.add_argument('--interval',type=int,default=900);parser.add_argument('--report',type=Path,required=True);args=parser.parse_args()
    asyncio.run(run(args.port,args.until,args.interval,args.report))
