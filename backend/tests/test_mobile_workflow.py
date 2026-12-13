import io
import threading
import zipfile

import pytest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from uuid import uuid4

from openpyxl import load_workbook
from PIL import Image

from app.db.models.room import Room
from app.recognition import engine
from tests.conftest import PREFIX, claim, make_full_zone_batch


def test_predictor_stays_on_its_construction_thread(monkeypatch):
    class Detector:
        crop_confirm_supported = True

        def __init__(self, *args, **kwargs):
            self.owner = threading.get_ident()

        def run(self, image):
            assert threading.get_ident() == self.owner
            return image

        recognize_crop = run

    monkeypatch.setattr(engine, 'OcrEngine', Detector)
    lane = engine._PinnedLane(SimpleNamespace(ocr_model_path='', OCR_DET_LIMIT_SIDE_LEN=1280), 0)
    try:
        with ThreadPoolExecutor(8) as workers:
            assert list(workers.map(lane.run, range(50))) == list(range(50))
            assert workers.submit(lane.recognize_crop, 'ok').result() == 'ok'
    finally:
        lane.worker.shutdown()


@pytest.mark.parametrize("photo_format", ["JPEG", "PNG"])
def test_mobile_photos_and_scoped_workbook(client, db, photo_format):
    batch = make_full_zone_batch(db)
    rooms = db.query(Room).order_by(Room.room_id).limit(2).all()
    room_id = rooms[0].room_id
    claim(db, batch.batch_id, [room_id], '盘点员')
    fields = dict(batch_id=batch.batch_id, room_id=room_id, photographer_role='tech', photographer_name='盘点员')
    stream = io.BytesIO()
    image = Image.new('RGB', (3200, 2400), 'white')
    image.paste('navy', (0, 0, 1600, 1200))
    image.save(stream, format=photo_format)
    files = {'file': ('photo.jpg', stream.getvalue(), f'image/{photo_format.lower()}')}
    host = client.post(f'{PREFIX}/host-photos/upload', data=fields, files=files).json()
    assert host['code'] == 0
    original = client.get(host['data']['photo_url'])
    assert original.content == stream.getvalue()
    thumb = client.get(host['data']['thumb_url'])
    assert max(Image.open(io.BytesIO(thumb.content)).size) <= 320
    records = client.get(f'{PREFIX}/rooms/{room_id}/records', params={'batch_id':batch.batch_id}).json()['data']
    assert records['host_photos'][0]['host_photo_id'] == host['data']['host_photo_id']
    assert records['total_count'] == 0
    fields.update(asset_name='测试设备', asset_type='采集卡', request_id=str(uuid4()))
    def register():
        return client.post(f'{PREFIX}/records/no-code', data=fields, files=files).json()['data']['record_id']
    assert register() == register()
    response = client.post(f'{PREFIX}/rooms/{room_id}/submit', json=fields)
    path = response.json()['data']['export_path']
    download = client.get(path)
    with zipfile.ZipFile(io.BytesIO(download.content)) as package:
        media = [package.read(n) for n in package.namelist() if n.startswith('xl/media/')]
        assert stream.getvalue() in media
    workbook = load_workbook(io.BytesIO(download.content))
    assert workbook.active['D2'].value == '无码'
    assert len(workbook.active._images) == 2
    workbook.close()
    assert client.get(f'{PREFIX}/rooms/{rooms[1].room_id}/exports/{batch.batch_id}').status_code == 403
    client.cookies.clear()
    assert client.get(path).status_code == 403


def test_delete_mistakes_after_submission(client, db):
    batch = make_full_zone_batch(db)
    room = db.query(Room).order_by(Room.room_id).first()
    claim(db, batch.batch_id, [room.room_id], '小王')
    fields = dict(batch_id=batch.batch_id, room_id=room.room_id, photographer_role='tech', photographer_name='小王')
    image = io.BytesIO()
    Image.new('RGB', (400, 300), 'navy').save(image, 'JPEG')
    files = {'file': ('photo.jpg', image.getvalue(), 'image/jpeg')}
    def upload(path, **extra):
        result = client.post(f'{PREFIX}/{path}', data={**fields, **extra}, files=files).json()
        assert result['code'] == 0, result
        return result['data']
    missed = upload('host-photos/upload')
    keep = upload('host-photos/upload')
    for name in ['误登记', '保留设备']:
        item = upload('records/no-code', asset_type='采集卡', asset_name=name, request_id=str(uuid4()))
        if name == '误登记':
            record_id = item['record_id']
    path = client.post(f'{PREFIX}/rooms/{room.room_id}/submit', json=fields).json()['data']['export_path']
    for suffix in [f'host-photos/{missed["host_photo_id"]}', f'records/{record_id}']:
        def remove(operator):
            return client.request('DELETE', f'{PREFIX}/{suffix}', json={'operator_name': operator}).json()['code']
        assert remove('其他人') == 4030
        assert remove('小王') == 0
        assert remove('小王') == 4040
    assert client.get(missed['photo_url']).status_code == 404
    assert client.get(missed['thumb_url']).status_code == 404
    data = client.get(f'{PREFIX}/rooms/{room.room_id}/records', params={'batch_id': batch.batch_id}).json()['data']
    assert [p['host_photo_id'] for p in data['host_photos']] == [keep['host_photo_id']]
    assert data['total_count'] == data['no_code_count'] == 1
    sheet = load_workbook(io.BytesIO(client.get(path).content)).active
    assert len(sheet._images) == 2
    assert [r['asset_name'] for r in data['items']] == ['保留设备']
    assert sum(row[3] == '无码' for row in sheet.values) == 1


def test_host_retry_saves_one_photo_per_capture(client, db):
    batch = make_full_zone_batch(db)
    room = db.query(Room).order_by(Room.room_id).first()
    claim(db, batch.batch_id, [room.room_id], '小陈')
    fields = dict(batch_id=batch.batch_id, room_id=room.room_id, photographer_role='tech', photographer_name='小陈')
    data = io.BytesIO()
    Image.new('RGB', (640, 480), 'grey').save(data, 'JPEG')
    files = {'file': ('camera.jpg', data.getvalue(), 'image/jpeg')}
    def upload(token):
        result = client.post(f'{PREFIX}/host-photos/upload', data={**fields, 'request_id': token}, files=files).json()
        assert result['code'] == 0, result
        return result['data']['host_photo_id']
    token = str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        first, retry = pool.map(upload, [token, token])
    assert first == retry
    assert upload(str(uuid4())) != first
    results = client.get(f'{PREFIX}/rooms/{room.room_id}/records', params={'batch_id':batch.batch_id}).json()['data']
    assert len(results['host_photos']) == 2
