# -*- coding: utf-8 -*-
"""认领接口（api-contract 6.1、6.2）；6.3 改派在 admin.py。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_db
from app.core.response import envelope
from app.schemas.claim import ClaimSubmitBody
from app.services import claim_service

router = APIRouter(tags=["认领"])


@router.post("/claims")
def submit_claims(body: ClaimSubmitBody, db=Depends(get_db)):
    """6.1 提交/追加认领（本人幂等，他人冲突进 conflicts，全部冲突 4091）。"""
    data = claim_service.submit_claims(db, body)
    return envelope(data=data)


@router.get("/claims/mine")
def my_claims(
    batch_id: int = Query(...),
    claimer_name: str = Query(...),
    db=Depends(get_db),
):
    """6.2 我的房间（带计数与提交状态）。"""
    data = claim_service.my_rooms(db, batch_id, claimer_name)
    return envelope(data=data)
