import io
import threading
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


def test_mobile_photos_and_scoped_workbook(client, db):
    batch = make_full_zone_batch(db)
    rooms = db.query(Room).order_by(Room.room_id).limit(2).all()
    room_id = rooms[0].room_id
    claim(db, batch.batch_id, [room_id], '盘点员')
    fields = dict(batch_id=batch.batch_id, room_id=room_id, photographer_role='tech', photographer_name='盘点员')
    stream = io.BytesIO()
    Image.new('RGB', (2400, 1800), 'white').save(stream, format='JPEG')
    files = {'file': ('photo.jpg', stream.getvalue(), 'image/jpeg')}
    host = client.post(f'{PREFIX}/host-photos/upload', data=fields, files=files).json()
    assert host['code'] == 0
    original = client.get(host['data']['photo_url'])
    assert Image.open(io.BytesIO(original.content)).size == (2400, 1800)
    records = client.get(f'{PREFIX}/rooms/{room_id}/records', params={'batch_id':batch.batch_id}).json()['data']
    assert records['host_photos'][0]['host_photo_id'] == host['data']['host_photo_id']
    assert records['total_count'] == 0
    fields.update(asset_name='测试设备', asset_type='采集卡', request_id=str(uuid4()))
    def register():
        return client.post(f'{PREFIX}/records/no-code', data=fields, files=files).json()['data']['record_id']
    assert register() == register()
    response = client.post(f'{PREFIX}/rooms/{room_id}/submit', json=fields)
    path = response.json()['data']['export_path']
    workbook = load_workbook(io.BytesIO(client.get(path).content))
    assert workbook.active['D2'].value == '无码'
    assert len(workbook.active._images) == 2
    workbook.close()
    assert client.get(f'{PREFIX}/rooms/{rooms[1].room_id}/exports/{batch.batch_id}').status_code == 403
    client.cookies.clear()
    assert client.get(path).status_code == 403
