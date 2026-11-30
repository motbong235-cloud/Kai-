"""
Pech Chhean ABA KHQR API — deposit payments for Kai- bot.
Docs: https://pech-chhean.com/  POST/GET  /api/aba/v1/payments/
Auth: Authorization: Bearer <key>
Create body: {"link": "<ABA PayWay receiving link>", "amount": "1.50"}
Paid when status is approved and paid is true (or terminal + paid).
"""
from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

BASE = (os.getenv("PECH_BASE_URL") or "https://pech-chhean.com/api/aba/v1/payments").rstrip("/")


def effective_key(cfg: dict | None = None) -> str:
    cfg = cfg or {}
    return (cfg.get("key") or os.getenv("PECH_API_KEY") or "").strip()


def effective_link(cfg: dict | None = None) -> str:
    cfg = cfg or {}
    return (cfg.get("payway_link") or os.getenv("PECH_PAYWAY_LINK") or "").strip()


def ready(cfg: dict | None = None) -> bool:
    return bool(effective_key(cfg) and effective_link(cfg))


def create_qr(amount: float, cfg: dict | None = None, prefer_wait: int = 15) -> dict[str, Any]:
    """
    POST create payment. Returns dict with payment_id, qr fields, status_url, paid, …
    Raises RuntimeError on hard failure.
    """
    import requests

    cfg = cfg or {}
    key = effective_key(cfg)
    link = effective_link(cfg)
    if not key:
        raise RuntimeError("PECH_API_KEY not set")
    if not link:
        raise RuntimeError("PECH_PAYWAY_LINK not set (ABA PayWay receiving link)")

    amt = f"{float(amount):.2f}"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "KaiBot-PechChhean/1.0",
    }
    if prefer_wait and prefer_wait > 0:
        headers["Prefer"] = f"wait={int(prefer_wait)}"

    r = requests.post(
        BASE + "/",
        json={"link": link, "amount": amt},
        headers=headers,
        timeout=(12, max(25, prefer_wait + 10)),
    )
    try:
        data = r.json() if r.content else {}
    except Exception:
        data = {"raw": (r.text or "")[:300]}

    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"HTTP {r.status_code}: {data}")

    if not isinstance(data, dict):
        raise RuntimeError(f"unexpected response: {data}")

    data["_http"] = r.status_code
    return data


def check_payment(payment_id: str = "", status_url: str = "", cfg: dict | None = None) -> dict[str, Any]:
    """GET payment status. Prefer status_url; else BASE/{payment_id}/."""
    import requests

    cfg = cfg or {}
    key = effective_key(cfg)
    url = (status_url or "").strip()
    if not url and payment_id:
        url = f"{BASE}/{payment_id}/"
    if not url:
        return {"paid": False, "terminal": False, "status": "unknown"}

    headers = {
        "Accept": "application/json",
        "User-Agent": "KaiBot-PechChhean/1.0",
    }
    if key:
        headers["Authorization"] = f"Bearer {key}"

    r = requests.get(url, headers=headers, timeout=(8, 20))
    try:
        data = r.json() if r.content else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data["_http"] = r.status_code
    return data


def is_paid(data: dict | None) -> bool:
    if not data or not isinstance(data, dict):
        return False
    if data.get("paid") is True:
        return True
    st = str(data.get("status") or "").lower()
    return st in ("approved", "paid", "completed", "success", "successful")


def is_terminal(data: dict | None) -> bool:
    if not data or not isinstance(data, dict):
        return False
    if data.get("terminal") is True:
        return True
    st = str(data.get("status") or "").lower()
    return st in ("approved", "paid", "completed", "expired", "failed", "cancelled", "canceled")
