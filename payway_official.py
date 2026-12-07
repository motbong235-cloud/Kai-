"""Official ABA PayWay QR API client (generate-qr + check-transaction-2).

Docs: https://developer.payway.com.kh/ (ABA QR API, Check Transaction)

Env (never commit real values):
  PAYWAY_MERCHANT_ID   merchant id given by ABA
  PAYWAY_API_KEY       "public key" (HMAC secret) given by ABA
  PAYWAY_BASE_URL      default: sandbox  https://checkout-sandbox.payway.com.kh
                       (production base URL: ask ABA, then set it here)
  PAYWAY_QR_TEMPLATE   default: template3_color
  PAYWAY_LIFETIME_MIN  default: 5   (QR life in minutes, min 3)
"""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone

import requests

SANDBOX_BASE = "https://checkout-sandbox.payway.com.kh"
_API = "/api/payment-gateway/v1/payments"

last_error = ""


# Admin-set values (from the bot UI) override env. Keys: merchant_id, api_key, base_url
runtime = {}


def merchant_id():
    return (runtime.get("merchant_id") or os.getenv("PAYWAY_MERCHANT_ID") or "").strip()


def api_key():
    return (runtime.get("api_key") or os.getenv("PAYWAY_API_KEY") or "").strip()


def base_url():
    return (runtime.get("base_url") or os.getenv("PAYWAY_BASE_URL") or SANDBOX_BASE).strip().rstrip("/")


def is_sandbox():
    return "sandbox" in base_url().lower()


def is_ready():
    return bool(merchant_id() and api_key())


def _req_time():
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def _hmac_b64(text, key):
    mac = hmac.new(key.encode(), text.encode(), hashlib.sha512).digest()
    return base64.b64encode(mac).decode()


def sign_generate_qr(p, key):
    """hash = b64(HMAC-SHA512(key, concat of fields in ABA's documented order)).
    Missing optional fields count as empty strings."""
    order = ("req_time", "merchant_id", "tran_id", "amount", "items", "first_name",
             "last_name", "email", "phone", "purchase_type", "payment_option",
             "callback_url", "return_deeplink", "currency", "custom_fields",
             "return_params", "payout", "lifetime", "qr_image_template")
    return _hmac_b64("".join(str(p.get(k, "")) for k in order), key)


def sign_check(req_time, mid, tran_id, key):
    return _hmac_b64(f"{req_time}{mid}{tran_id}", key)


def new_tran_id(uid):
    """<= 20 chars, unique: K + unix ts(10) + 4 digits of uid + 2 random-ish."""
    return f"K{int(time.time())}{int(uid) % 10000:04d}{int(time.time() * 1000) % 100:02d}"[:20]


def _amount_value(amount):
    a = round(float(amount), 2)
    return int(a) if a == int(a) else a


def create_qr(uid, amount, tran_id=None, currency="USD", callback_url=""):
    """Returns dict {tran_id, qr_string, qr_image, deeplink, amount} or None
    (see payway_official.last_error)."""
    global last_error
    if not is_ready():
        last_error = "PAYWAY_MERCHANT_ID / PAYWAY_API_KEY not set"
        return None
    tran_id = tran_id or new_tran_id(uid)
    body = {
        "req_time": _req_time(),
        "merchant_id": merchant_id(),
        "tran_id": tran_id,
        "amount": _amount_value(amount),
        "currency": currency,
        "payment_option": "abapay_khqr",
        "lifetime": int(os.getenv("PAYWAY_LIFETIME_MIN", "5") or 5),
        "qr_image_template": os.getenv("PAYWAY_QR_TEMPLATE", "template3_color"),
    }
    if callback_url:
        body["callback_url"] = base64.b64encode(callback_url.encode()).decode()
    body["hash"] = sign_generate_qr(body, api_key())
    try:
        r = requests.post(base_url() + _API + "/generate-qr", json=body,
                          headers={"Content-Type": "application/json"}, timeout=(10, 40))
        data = r.json() if r.content else {}
    except Exception as e:
        last_error = f"{type(e).__name__}: {e}"
        return None
    st = (data.get("status") or {}) if isinstance(data, dict) else {}
    if str(st.get("code")) != "0" or not data.get("qrString"):
        last_error = f"HTTP {r.status_code} code={st.get('code')} msg={st.get('message')} trace={st.get('trace_id')}"
        return None
    return {
        "tran_id": tran_id,
        "qr_string": data.get("qrString") or "",
        "qr_image": data.get("qrImage") or "",
        "deeplink": data.get("abapay_deeplink") or "",
        "amount": data.get("amount"),
    }


def check_detail(tran_id):
    """{paid, amount, status, raw}. paid only when APPROVED (code 0, not PRE-AUTH)."""
    out = {"paid": False, "amount": None, "status": "", "raw": {}}
    if not tran_id or not is_ready():
        return out
    rt = _req_time()
    body = {"req_time": rt, "merchant_id": merchant_id(), "tran_id": tran_id,
            "hash": sign_check(rt, merchant_id(), tran_id, api_key())}
    try:
        r = requests.post(base_url() + _API + "/check-transaction-2", json=body,
                          headers={"Content-Type": "application/json"}, timeout=(8, 25))
        data = r.json() if r.content else {}
    except Exception:
        return out
    d = (data.get("data") or {}) if isinstance(data, dict) else {}
    out["raw"] = {k: d.get(k) for k in ("payment_status_code", "payment_status",
                                          "payment_amount", "payment_currency", "apv")}
    out["status"] = str(d.get("payment_status") or "")
    try:
        code = int(d.get("payment_status_code"))
    except (TypeError, ValueError):
        code = None
    out["paid"] = code == 0 and out["status"].upper() == "APPROVED"
    try:
        out["amount"] = round(float(d.get("payment_amount")), 2)
    except (TypeError, ValueError):
        pass
    return out


def check(tran_id):
    return bool(check_detail(tran_id).get("paid"))
