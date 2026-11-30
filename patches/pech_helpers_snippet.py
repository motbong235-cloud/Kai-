# ── Pech Chhean ABA KHQR (pech-chhean.com) ──
PECH_API_KEY = os.getenv("PECH_API_KEY", "")
PECH_PAYWAY_LINK = os.getenv("PECH_PAYWAY_LINK", "")
PECH_CFG_FILE = _dpath("smm_pech.json")
pech_cfg = _load(PECH_CFG_FILE, {"key": "", "payway_link": "", "enabled": True})
if PECH_API_KEY and not (pech_cfg.get("key") or "").strip():
    pech_cfg["key"] = PECH_API_KEY
if PECH_PAYWAY_LINK and not (pech_cfg.get("payway_link") or "").strip():
    pech_cfg["payway_link"] = PECH_PAYWAY_LINK
try:
    if pech_cfg.get("key") or pech_cfg.get("payway_link"):
        _save(PECH_CFG_FILE, pech_cfg)
except Exception:
    pass

_pech_mod = None
try:
    import pech_chhean as _pech_mod
except Exception as _pe:
    logger.warning("[pech] import failed: %s", _pe)

def _pech_cfg():
    return pech_cfg if isinstance(pech_cfg, dict) else {}

def has_pech():
    if not _pech_mod:
        return False
    try:
        return bool(_pech_mod.ready(_pech_cfg()))
    except Exception:
        return False

def is_pech_enabled():
    return bool(is_pay_method_enabled("pech"))

_last_pech_error = ""

def _pech_create(uid, amount):
    global _last_pech_error
    _last_pech_error = ""
    if not _pech_mod:
        _last_pech_error = "pech module missing"
        return None
    try:
        return _pech_mod.create_qr(float(amount), _pech_cfg(), prefer_wait=15)
    except Exception as e:
        _last_pech_error = str(e)
        logger.warning("[pech] create: %s", e)
        return None

def _pech_check(payment_id, status_url=""):
    if not _pech_mod:
        return False
    try:
        data = _pech_mod.check_payment(
            payment_id=str(payment_id or ""),
            status_url=status_url or "",
            cfg=_pech_cfg(),
        )
        return bool(_pech_mod.is_paid(data))
    except Exception as e:
        logger.debug("[pech] check: %s", e)
        return False

def _pech_decode_b64_image(val):
    """Return PNG/JPEG bytes from base64 or data-URI, else None."""
    if not val or not isinstance(val, str):
        return None
    raw = val.strip()
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        import base64 as _b64
        blob = _b64.b64decode(raw, validate=False)
        if blob and len(blob) > 80:
            return blob
    except Exception:
        pass
    return None

def _pech_fetch_card_bytes(data, payment_id=""):
    """Prefer official QR *card* image from Pech API response."""
    if not isinstance(data, dict):
        data = {}
    # 1) Card base64 fields (preferred — branded payment card)
    for k in (
        "qr_card_png_base64",
        "card_png_base64",
        "qr_card_base64",
        "qr_png_base64",
        "qr_image_base64",
        "image_base64",
    ):
        blob = _pech_decode_b64_image(data.get(k))
        if blob:
            return blob
    # 2) Direct URL to card / png
    for k in (
        "qr_card_png_url",
        "qr_card_url",
        "card_url",
        "qr_image_url",
        "qr_png_url",
        "image_url",
    ):
        url = data.get(k)
        if isinstance(url, str) and url.startswith("http"):
            try:
                import requests as _rq
                key = (_pech_cfg().get("key") or "").strip()
                headers = {"User-Agent": "KaiBot-Pech/1.0"}
                if key:
                    headers["Authorization"] = f"Bearer {key}"
                r = _rq.get(url, headers=headers, timeout=20)
                if r.status_code < 400 and r.content and len(r.content) > 80:
                    return r.content
            except Exception as e:
                logger.debug("[pech] card url %s: %s", k, e)
    # 3) Download card endpoint: GET .../payments/{id}/card or similar
    pid = str(payment_id or data.get("payment_id") or "").strip()
    if pid:
        base = "https://pech-chhean.com/api/aba/v1/payments"
        for path in (f"{base}/{pid}/card", f"{base}/{pid}/card.png", f"{base}/{pid}/qr-card"):
            try:
                import requests as _rq
                key = (_pech_cfg().get("key") or "").strip()
                headers = {"User-Agent": "KaiBot-Pech/1.0", "Accept": "image/*,application/json"}
                if key:
                    headers["Authorization"] = f"Bearer {key}"
                r = _rq.get(path, headers=headers, timeout=20)
                if r.status_code < 400 and r.content:
                    ctype = (r.headers.get("content-type") or "").lower()
                    if "image" in ctype or r.content[:8].startswith(b"\x89PNG") or r.content[:2] == b"\xff\xd8":
                        return r.content
                    # JSON with base64 inside
                    try:
                        j = r.json()
                        for kk in ("qr_card_png_base64", "qr_png_base64", "data"):
                            blob = _pech_decode_b64_image(j.get(kk) if isinstance(j, dict) else None)
                            if blob:
                                return blob
                    except Exception:
                        pass
            except Exception as e:
                logger.debug("[pech] card path %s: %s", path, e)
    return None

def _send_deposit_qr_pech(uid, amount, promo_code_name=None, bonus=0.0, promo_bonus=0.0, auto_bonus=0.0):
    uid_str = str(uid)
    amount = float(amount)
    _gen_msg = None
    try:
        _gen_msg = bot.send_message(uid, "⏳ កំពុងបង្កើត QR (ABA KHQR)…")
    except Exception:
        pass
    data = _pech_create(uid, amount)
    if _gen_msg:
        try:
            bot.delete_message(uid, _gen_msg.message_id)
        except Exception:
            pass
    if not data:
        bot.send_message(
            uid,
            f"❌ មិនអាចបង្កើត QR បាន\n<code>{_last_pech_error or 'unknown'}</code>\n"
            "ពិនិត្យ API Key + PayWay Link (Admin → Pech ABA KHQR)",
            parse_mode="HTML",
            reply_markup=main_kb(uid),
        )
        return
    payment_id = str(data.get("payment_id") or data.get("id") or "")
    status_url = str(data.get("status_url") or "")
    qr_data = data.get("qr_data") or data.get("qr_string") or data.get("qr") or ""
    dep_id = f"pech_{payment_id or int(time.time())}"
    smm_deps[dep_id] = {
        "uid": uid_str,
        "amount": amount,
        "status": "pending",
        "method": "pech",
        "reference": payment_id,
        "status_url": status_url,
        "ts": time.time(),
        "promo": promo_code_name,
        "bonus": float(bonus or 0) + float(promo_bonus or 0) + float(auto_bonus or 0),
        "promo_bonus": float(promo_bonus or 0),
        "auto_bonus": float(auto_bonus or 0),
    }
    _save(SMM_DEP_FILE, smm_deps)

    exp = data.get("qr_expires_at") or data.get("expires_at") or ""
    exp_line = f"\n⏱ ផុតកំណត់: <code>{exp}</code>" if exp else ""
    cap = (
        f"💳 <b>ABA KHQR</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 ចំនួន: <b>${amount:.2f}</b>\n"
        f"🔖 <code>{payment_id or dep_id}</code>"
        f"{exp_line}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📱 ស្កេន QR ឬចុច «OPEN ABA Mobile»\n"
        f"✅ បង់រួច Balance ចូលស្វ័យប្រវត្តិ"
    )

    # Inline: OPEN ABA Mobile (Telegram needs https)
    kb_pay = None
    try:
        aba_https = None
        link_src = (
            data.get("abapay_deeplink")
            or data.get("aba_deeplink")
            or data.get("deeplink")
            or data.get("deep_link")
            or qr_data
            or ""
        )
        if link_src and "_aba_mobile_https_link" in globals():
            aba_https = _aba_mobile_https_link(link_src)
        if not aba_https and qr_data and "_aba_mobile_https_link" in globals():
            aba_https = _aba_mobile_https_link(str(qr_data))
        if aba_https and str(aba_https).startswith("http"):
            kb_pay = InlineKeyboardMarkup()
            try:
                kb_pay.add(InlineKeyboardButton("🏦 OPEN ABA Mobile", url=str(aba_https), color="active"))
            except TypeError:
                kb_pay.add(InlineKeyboardButton("🏦 OPEN ABA Mobile", url=str(aba_https)))
    except Exception as _e:
        logger.debug("[pech] open aba btn: %s", _e)
        kb_pay = None


    photo_sent = False
    # 1) Official Pech QR card (if API returns card image)
    card_blob = _pech_fetch_card_bytes(data, payment_id)
    if card_blob:
        try:
            bot.send_photo(uid, card_blob, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
            photo_sent = True
        except Exception as e:
            logger.warning("[pech] send card: %s", e)

    # 2) Local ABA-style KHQR card from qr_data payload
    if not photo_sent and qr_data:
        try:
            fn = globals().get("_build_qr_image") or globals().get("build_qr_image")
            if fn:
                buf = fn(str(qr_data), amount=amount, ref=payment_id or dep_id, label="ABA KHQR")
                if hasattr(buf, "seek"):
                    buf.seek(0)
                bot.send_photo(uid, buf, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
                photo_sent = True
            else:
                import qrcode as _qr
                img = _qr.make(str(qr_data))
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                buf.seek(0)
                bot.send_photo(uid, buf, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
                photo_sent = True
        except Exception as e:
            logger.warning("[pech] qr card: %s", e)

    if not photo_sent:
        bot.send_message(uid, cap, parse_mode="HTML", reply_markup=kb_pay)

    try:
        pnotify(
            f"🆕 <b>QR (ABA KHQR)</b>\n👤 <code>{uid_str}</code>\n"
            f"💵 ${amount:.2f}\n🔖 <code>{payment_id}</code>"
        )
    except Exception:
        pass

    def _checker(ref):
        d = smm_deps.get(dep_id) or {}
        return _pech_check(d.get("reference") or payment_id, d.get("status_url") or status_url)

    try:
        threading.Thread(
            target=_watch_deposit,
            args=(uid, uid_str, dep_id, amount, payment_id or dep_id),
            kwargs={"checker": _checker},
            daemon=True,
        ).start()
    except Exception as e:
        logger.warning("[pech] watch: %s", e)
