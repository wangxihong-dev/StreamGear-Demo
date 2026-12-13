"""Exercise a submitted room through 50 separate, cookie-isolated mobile clients."""
import asyncio
import io
import time
import uuid
import zipfile

import httpx
from openpyxl import load_workbook
from PIL import Image


async def verify_workflows(base_url, batch, rooms, device_photo, host_image=None):
    if host_image is None:
        stream = io.BytesIO()
        Image.new('RGB', (3200, 2200), 'navy').save(stream, format='JPEG')
        host_image = stream.getvalue()

    async def one(index, room):
        async with httpx.AsyncClient(base_url=base_url, timeout=160, trust_env=False) as client:
            form = dict(batch_id=batch, room_id=room, photographer_role='tech', photographer_name=f'tester{index}')
            payload = dict(**form, request_id=str(uuid.uuid4()), asset_name='无标设备', asset_type='采集卡')
            async def register():
                r = await client.post('records/no-code', data=payload, files={'file': ('device.jpg', device_photo, 'image/jpeg')})
                assert r.json()['code'] == 0, r.text[:160]
                return r.json()['data']['record_id']
            first, retry = await asyncio.gather(register(), register())
            assert first == retry
            r = await client.post('host-photos/upload', data=form, files={'file': ('host.jpg', host_image, 'image/jpeg')})
            assert r.json()['code'] == 0, r.text[:160]
            original = await client.get(base_url.join(r.json()['data']['photo_url']))
            assert original.content == host_image
            r = await client.post(f'rooms/{room}/submit', json=dict(**form, force=True))
            assert r.json()['code'] == 0, r.text[:160]
            download = await client.get(base_url.join(r.json()['data']['export_path']))
            download.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(download.content)) as package:
                assert any(package.read(path) == host_image for path in package.namelist() if path.startswith('xl/media/'))
            workbook = load_workbook(io.BytesIO(download.content))
            sheet = workbook.active
            assert sum(row[3] == '无码' for row in sheet.values) == 1
            assert len(sheet._images) >= 2
            workbook.close()
            other_room = rooms[(index+1) % len(rooms)]
            assert (await client.get(base_url.join(f'/api/v1/rooms/{other_room}/exports/{batch}'))).status_code == 403

    start = time.monotonic()
    await asyncio.gather(*(one(i, room) for i, room in enumerate(rooms)))
    print(f'{len(rooms)} no-code retries, HD readbacks, submitted-room XLSX downloads verified in {time.monotonic()-start:.2f}s', flush=True)
