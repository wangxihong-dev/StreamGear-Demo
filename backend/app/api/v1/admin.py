# -*- coding: utf-8 -*-
"""后台口令（13.1/13.2）、批次结束（4.3）、改派（6.3）。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Response

from app.core.deps import get_db, require_admin
from app.core.response import BusinessError, CODE_WRONG_PASSWORD, envelope
from app.core.security import (
    COOKIE_NAME,
    COOKIE_PATH,
    create_token,
    expires_at,
    token_max_age_seconds,
    verify_password,
)
from app.schemas.admin import LoginBody
from app.schemas.batch import BatchCloseBody
from app.schemas.claim import ReassignBody
from app.services import batch_service, claim_service
from app.services.serializers import claim_to_dict

router = APIRouter(prefix="/admin", tags=["后台"])


@router.post("/auth/login")
def login(body: LoginBody, response: Response, db=Depends(get_db)):
    """13.1 口令校验 → 签发 HttpOnly Cookie。"""
    if not verify_password(body.password):
        raise BusinessError(CODE_WRONG_PASSWORD, "口令错误，请重试")
    token = create_token()
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=token_max_age_seconds(),
        httponly=True,
        path=COOKIE_PATH,
        samesite="lax",
    )
    return envelope(data={
        "role": "admin",
        "expires_at": expires_at(datetime.now()),
    })


@router.post("/auth/logout")
def logout(response: Response):
    """13.2 登出（清除 Cookie）。"""
    response.delete_cookie(key=COOKIE_NAME, path=COOKIE_PATH)
    return envelope(data={"logged_out": True})


@router.post("/batches/{batch_id}/close", dependencies=[Depends(require_admin)])
def close_batch(batch_id: int, body: BatchCloseBody, db=Depends(get_db)):
    """4.3 结束批次（幂等）。"""
    batch = batch_service.close_batch(db, batch_id, body.closed_by_name)
    from app.services.serializers import batch_to_dict
    return envelope(data=batch_to_dict(batch))


@router.post("/claims/reassign", dependencies=[Depends(require_admin)])
def reassign_claim(body: ReassignBody, db=Depends(get_db)):
    """6.3 房间改派（同事务旧行 reassigned + 新行 active）。"""
    claim = claim_service.reassign(db, body)
    return envelope(data=claim)
