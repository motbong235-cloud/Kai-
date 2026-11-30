"""
KHQR PAY (khqrpay.site) — ABA + Bakong KHQR API for Kai- bot.
Docs: https://khqrpay.site/docs
Auth: Authorization: Bearer sk_…
Create ABA:  POST /api/v1/aba/create    body: {amount}
Create Bakong: POST /api/v1/bakong/create body: {amount}
Status: GET /api/v1/payment?id=
"""
from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

BASE = (os.getenv("KQP_BASE_URL") or "https://khqrpay.site").rstrip("/")


def effective_key(cfg: dict | None = None) -> str:
    cfg = cfg or {}
    return (cfg.get("key") or os.getenv("KQP_API_KEY") or os.getenv("KHQRPAY_SITE_KEY") or "").strip()


def effective_rail(cfg: dict | None = None) -> str:
    """aba | bakong"""
    cfg = cfg or {}
    r = (cfg.get("rail") or os.getenv("KQP_RAIL") or "aba").strip().lower()
    return "bakong" if r in ("bakong", "bk", "b") else "aba"


def ready(cfg: dict | None = None) -> bool:
    return bool(effective_key(cfg))


def create_payment(amount: float, cfg: dict | None = None, webhook: str = "") -> dict[str, Any]:
    import requests

    cfg = cfg or {}
    key = effective_key(cfg)
    if not key:
        raise RuntimeError("KQP_API_KEY not set")

    rail = effective_rail(cfg)
    path = "/api/v1/bakong/create" if rail == "bakong" else "/api/v1/aba/create"
    body: dict[str, Any] = {"amount": round(float(amount), 2)}
    wh = (webhook or cfg.get("webhook") or "").strip()
    if wh:
        body["webhook"] = wh

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "KaiBot-KHQRPaySite/1.0",
    }
    # Idempotency optional
    try:
        import uuid as _uuid
        headers["Idempotency-Key"] = f"kai-{int(__import__('time').time())}-{_uuid.uuid4().hex[:10]}"
    except Exception:
        pass

    r = requests.post(BASE + path, json=body, headers=headers, timeout=(12, 45))
    try:
        data = r.json() if r.content else {}
    except Exception:
        data = {"raw": (r.text or "")[:300]}

    if r.status_code >= 400 or (isinstance(data, dict) and data.get("ok") is False):
        err = data.get("error") or data.get("msg") or data
        raise RuntimeError(f"HTTP {r.status_code}: {err}")

    if not isinstance(data, dict):
        raise RuntimeError(f"unexpected response: {data}")
    data["_rail"] = rail
    data["_http"] = r.status_code
    return data


def check_payment(payment_id: str, cfg: dict | None = None) -> dict[str, Any]:
    import requests

    cfg = cfg or {}
    key = effective_key(cfg)
    pid = str(payment_id or "").strip()
    if not pid:
        return {"status": "unknown", "paid": False}
    headers = {
        "Accept": "application/json",
        "User-Agent": "KaiBot-KHQRPaySite/1.0",
    }
    if key:
        headers["Authorization"] = f"Bearer {key}"
    r = requests.get(
        f"{BASE}/api/v1/payment",
        params={"id": pid},
        headers=headers,
        timeout=(8, 20),
    )
    try:
        data = r.json() if r.content else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    # payment nested under payment sometimes
    pay = data.get("payment") if isinstance(data.get("payment"), dict) else data
    if not isinstance(pay, dict):
        pay = data
    pay["_http"] = r.status_code
    return pay


def is_paid(data: dict | None) -> bool:
    if not data or not isinstance(data, dict):
        return False
    st = str(data.get("status") or "").strip().lower()
    if st == "paid":
        return True
    if data.get("paid") is True:
        return True
    return False
