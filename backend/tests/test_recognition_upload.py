# -*- coding: utf-8 -*-
"""8.1 上传分支处理与事务边界（识别引擎全部 mock）。

覆盖：绿建记录+原子移动、同房间 4090、橙不建记录、黄草稿+确认、4130/4150、
临时文件零残留（有记录必有文件、无记录无文件）。
"""
import io
import os

import pytest
from PIL import Image

from app.core.config import get_settings
from app.services import recognition_service
from tests.conftest import claim, make_full_zone_batch, seed_rooms

PREFIX = "/api/v1"


def _jpeg(color=(200, 200, 200)):
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), color).save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def _payload(branch, **kw):
    base = {
        "asset_no": "", "code_type": None, "confidence": None,
        "asset_type": "", "asset_name": "", "brand": "", "sku": "",
        "ocr_raw_text": "", "branch": branch, "suspect_positions": [],
    }
    base.update(kw)
    return base


@pytest.fixture
def room_setup(db):
    batch = make_full_zone_batch(db)
    rooms = seed_rooms(db)
    rid = rooms["7104"]
    claim(db, batch.batch_id, [rid], "识别测试员", color="blue")
    return batch.batch_id, rid


def _tmp_files():
    return os.listdir(get_settings().upload_path / ".tmp")


def _upload(client, bid, rid, img, name="识别测试员"):
    return client.post(
        f"{PREFIX}/recognition/upload",
        files={"file": ("tag.jpg", img, "image/jpeg")},
        data={"room_id": str(rid), "batch_id": str(bid),
              "photographer_role": "tech", "photographer_name": name},
    )


def test_green_creates_record_and_moves_file(db, client, monkeypatch, room_setup):
    bid, rid = room_setup
    payload = _payload("green", asset_no="2091070878", code_type="barcode",
                       confidence="high", asset_type="补光灯",
                       asset_name="南冠补光灯", brand="南冠")
    monkeypatch.setattr(recognition_service, "_recognize", lambda image: payload)
    r = _upload(client, bid, rid, _jpeg())
    d = r.json()
    assert d["code"] == 0
    assert d["data"]["branch"] == "green"
    rec = d["data"]["record"]
    assert rec["status"] == "normal"
    assert rec["asset_no"] == "2091070878"
    # 正式文件存在，临时目录无残留
    from app.services import storage_service
    assert storage_service.absolute_path(
        rec["tag_photo_url"].removeprefix("/uploads/")).exists()
    assert storage_service.absolute_path(
        rec["tag_thumb_url"].removeprefix("/uploads/")).exists()
    assert _tmp_files() == []


def test_green_same_room_4090_and_no_tmp(db, client, monkeypatch, room_setup):
    bid, rid = room_setup
    payload = _payload("green", asset_no="2091070878", code_type="barcode",
                       confidence="high")
    monkeypatch.setattr(recognition_service, "_recognize", lambda image: payload)
    _upload(client, bid, rid, _jpeg())
    r = _upload(client, bid, rid, _jpeg((100, 100, 100)))
    d = r.json()
    assert d["code"] == 4090
    # 4090 响应四要素：缩略图/人/时间/编号
    existing = d["data"]["existing"]
    assert existing["photographer_name"] == "识别测试员"
    assert existing["asset_no"] == "2091070878"
    assert existing["tag_thumb_url"]
    assert existing["shot_at"]
    assert _tmp_files() == []


def test_orange_no_record_no_file(db, client, monkeypatch, room_setup):
    bid, rid = room_setup
    payload = _payload("orange")
    monkeypatch.setattr(recognition_service, "_recognize", lambda image: payload)
    r = _upload(client, bid, rid, _jpeg())
    d = r.json()
    assert d["code"] == 0
    assert d["data"]["branch"] == "orange"
    assert d["data"]["record"] is None
    from app.db.models.device_record import DeviceRecord
    assert db.query(DeviceRecord).count() == 0
    assert _tmp_files() == []


def test_yellow_draft_then_confirm(db, client, monkeypatch, room_setup):
    bid, rid = room_setup
    payload = _payload("yellow", asset_no="024070???", code_type="ocr",
                       confidence="medium", suspect_positions=[6, 7, 8])
    monkeypatch.setattr(recognition_service, "_recognize", lambda image: payload)
    r = _upload(client, bid, rid, _jpeg())
    d = r.json()
    assert d["code"] == 0
    assert d["data"]["branch"] == "yellow"
    draft_id = d["data"]["record"]["record_id"]
    assert d["data"]["record"]["status"] == "uncertain"

    # 8.4 确认修正编号
    r = client.post(f"{PREFIX}/records/{draft_id}/confirm",
                    json={"photographer_name": "识别测试员", "asset_no": "2091070416"})
    cd = r.json()
    assert cd["code"] == 0
    assert cd["data"]["status"] == "normal"
    assert cd["data"]["asset_no"] == "2091070416"
    assert cd["data"]["code_type"] == "manual"
    assert _tmp_files() == []


def test_confirm_wrong_status_4094(db, client, monkeypatch, room_setup):
    bid, rid = room_setup
    payload = _payload("green", asset_no="2091070878", code_type="barcode",
                       confidence="high")
    monkeypatch.setattr(recognition_service, "_recognize", lambda image: payload)
    d = _upload(client, bid, rid, _jpeg()).json()
    rid2 = d["data"]["record"]["record_id"]
    r = client.post(f"{PREFIX}/records/{rid2}/confirm",
                    json={"photographer_name": "识别测试员", "asset_no": "2091070416"})
    assert r.json()["code"] == 4094


def test_oversized_4130(db, client, room_setup):
    bid, rid = room_setup
    big = b"\x00" * (12 * 1024 * 1024 + 1)
    r = _upload(client, bid, rid, big)
    assert r.json()["code"] == 4130
    assert _tmp_files() == []


def test_bad_extension_4150(db, client, room_setup):
    bid, rid = room_setup
    r = client.post(
        f"{PREFIX}/recognition/upload",
        files={"file": ("tag.gif", _jpeg(), "image/gif")},
        data={"room_id": str(rid), "batch_id": str(bid),
              "photographer_role": "tech", "photographer_name": "识别测试员"},
    )
    assert r.json()["code"] == 4150
    assert _tmp_files() == []


def test_recognize_failure_cleans_tmp(db, client, monkeypatch, room_setup):
    bid, rid = room_setup

    def _boom(image):
        raise RuntimeError("ocr crashed")

    monkeypatch.setattr(recognition_service, "_recognize", _boom)
    r = _upload(client, bid, rid, _jpeg())
    assert r.json()["code"] == 5000
    assert _tmp_files() == []
