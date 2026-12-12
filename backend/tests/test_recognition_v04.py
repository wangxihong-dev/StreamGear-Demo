# -*- coding: utf-8 -*-
"""v0.4 条码投票、局部 OCR 与主机完整性纯计算回归。"""
from PIL import Image

from app.recognition import barcode as barcode_module
from app.recognition.barcode import BarcodeHit, _Variant, scan_barcode
from app.recognition.host_validation import validate_host_photo
from app.recognition.pipeline import _classify_ocr, _Reading, _ten_digits
from app.recognition.serial import serial_rois
from scripts.make_host_validation_fixtures import make_complete


def test_real_zxing_code128_is_barcode_first_green():
    scan = scan_barcode(make_complete(), include_legacy=False)
    assert scan.branch == "green"
    assert scan.asset_no == "2091070414"
    assert scan.hit is not None and scan.hit.method == "zxing_original"
    assert scan.attempts == 1


def test_different_preprocessed_variants_go_to_yellow(monkeypatch):
    image = Image.new("RGB", (120, 80), "white")
    variants = [
        _Variant("gray_scaled", 0, image),
        _Variant("otsu_rotated", 90, image),
    ]
    monkeypatch.setattr(barcode_module, "_preprocessed_variants", lambda _image: variants)

    def fake_decode(variant, return_errors=False):
        del return_errors
        if variant.name == "zxing_original":
            return []
        value = "2091070413" if variant.name == "gray_scaled" else "2091070414"
        return [BarcodeHit(value, variant.angle, variant.name, (1, 1, 50, 20), True)]

    monkeypatch.setattr(barcode_module, "_decode_variant", fake_decode)
    scan = scan_barcode(image, include_legacy=False)
    assert scan.branch == "yellow"
    assert scan.distinct_values == ["2091070413", "2091070414"]
    assert scan.methods[-2:] == ["gray_scaled", "otsu_rotated"]


def test_single_low_evidence_variant_requires_confirmation(monkeypatch):
    image = Image.new("RGB", (120, 80), "white")
    monkeypatch.setattr(
        barcode_module, "_preprocessed_variants",
        lambda _image: [_Variant("gray_scaled", 0, image)],
    )
    monkeypatch.setattr(
        barcode_module, "_decode_variant",
        lambda variant, return_errors=False: (
            [] if variant.name == "zxing_original"
            else [BarcodeHit("2091070414", 0, variant.name, None, True)]
        ),
    )
    scan = scan_barcode(image, include_legacy=False)
    assert scan.branch == "yellow"
    assert scan.asset_no == "2091070414"


def test_fallback_ocr_is_local_and_limited_to_two_directions():
    landscape = Image.new("RGB", (1440, 1080), "white")
    portrait = Image.new("RGB", (1080, 1440), "white")
    assert [roi.angle for roi in serial_rois(landscape, None)] == [0, 90]
    assert [roi.angle for roi in serial_rois(portrait, None)] == [0, 180]
    for roi in serial_rois(portrait, None):
        assert roi.image.width < portrait.width
        assert roi.image.height < portrait.height


def test_ocr_accepts_only_ten_digits_and_does_not_extract_other_fields():
    assert _ten_digits("2091070414") == "2091070414"
    assert _ten_digits("209107041") == ""
    assert _ten_digits("20910704140") == ""
    assert _ten_digits("ABC-2024") == ""
    payload = _classify_ocr([_Reading("2091070414", "2091070414", 0.96, 0, 0)], 0.85)
    assert payload.branch == "green"
    assert payload.asset_no == "2091070414"
    assert payload.asset_name == payload.brand == payload.sku == ""
    assert _classify_ocr([], 0.85).branch == "orange"


def test_host_complete_barcode_and_serial_pass_but_cropped_barcode_fails():
    complete = make_complete()
    result = validate_host_photo(complete)
    assert result.ok, result.message
    assert result.barcode_box is not None
    x0, _, x1, _ = result.barcode_box
    incomplete = complete.crop((0, 0, int(x0 + (x1 - x0) * 0.65), complete.height))
    rejected = validate_host_photo(incomplete)
    assert not rejected.ok
    assert "完整" in rejected.message
