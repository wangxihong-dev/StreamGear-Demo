# -*- coding: utf-8 -*-
"""绿/黄/橙分级与疑似位（architecture 3.4，阈值 0.85/0.60）。"""
from app.recognition.extract import NumberCandidate, classify


def cand(number, score, angle, regex_hit=True):
    return NumberCandidate(
        number=number, raw_line=number, score=score, angle=angle,
        line_index=0, regex_hit=regex_hit,
    )


def test_green_two_angles_same_number_high_score():
    r = classify({0: cand("2091070878", 0.95, 0), 180: cand("2091070878", 0.90, 180)})
    assert r.branch == "green"
    assert r.asset_no == "2091070878"
    assert r.confidence == "high"
    assert r.suspect_positions == []


def test_green_threshold_boundary_085():
    # 最低分恰好 0.85，达标
    r = classify({0: cand("2091070878", 0.99, 0), 90: cand("2091070878", 0.85, 90)})
    assert r.branch == "green"


def test_yellow_low_score_below_threshold():
    # 两方向一致但最低分 0.84 < 0.85 → 黄
    r = classify({0: cand("2091070878", 0.99, 0), 180: cand("2091070878", 0.84, 180)})
    assert r.branch == "yellow"
    assert r.confidence == "medium"


def test_yellow_single_angle():
    r = classify({0: cand("2091070878", 0.99, 0), 180: None, 90: None, 270: None})
    assert r.branch == "yellow"


def test_yellow_weak_regex_hit():
    # 两方向一致但未命中冻结正则（弱证据），不允许绿
    r = classify({
        0: cand("091070416", 0.99, 0, regex_hit=False),
        180: cand("091070416", 0.99, 180, regex_hit=False),
    })
    assert r.branch == "yellow"


def test_yellow_suspect_positions():
    # 两方向读数不同且等长：差异位置标 ?（2091070417 vs 2224070417，第 2 位 0/2 不同）
    r = classify({
        0: cand("2091070417", 0.95, 0),
        180: cand("2224070417", 0.90, 180, regex_hit=False),
    })
    assert r.branch == "yellow"
    assert r.asset_no[1] == "?"
    assert r.asset_no[0] == "2"
    assert 1 in r.suspect_positions


def test_orange_no_candidates():
    r = classify({0: None, 90: None, 180: None, 270: None})
    assert r.branch == "orange"
    assert r.asset_no == ""
    assert r.confidence is None


def test_orange_empty_dict():
    r = classify({})
    assert r.branch == "orange"
