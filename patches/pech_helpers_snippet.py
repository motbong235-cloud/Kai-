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
        return _pech_mod.create_qr(float(amount), _pech_cfg(), prefer_wait=12)
    except Exception as e:
        _last_pech_error = str(e)
        logger.warning("[pech] create: %s", e)
        return None

def _pech_check(payment_id, status_url=""):
    if not _pech_mod:
        return False
    try:
        data = _pech_mod.check_payment(payment_id=str(payment_id or ""), status_url=status_url or "", cfg=_pech_cfg())
        return bool(_pech_mod.is_paid(data))
    except Exception as e:
        logger.debug("[pech] check: %s", e)
        return False

def _send_deposit_qr_pech(uid, amount, promo_code_name=None, bonus=0.0, promo_bonus=0.0, auto_bonus=0.0):
    uid_str = str(uid)
    amount = float(amount)
    _gen_msg = None
    try:
        _gen_msg = bot.send_message(uid, "⏳ កំពុងបង្កើត QR (Pech ABA KHQR)…")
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
            "ពិនិត្យ PECH_API_KEY + PECH_PAYWAY_LINK",
            parse_mode="HTML",
            reply_markup=main_kb(uid),
        )
        return
    payment_id = str(data.get("payment_id") or data.get("id") or "")
    status_url = str(data.get("status_url") or "")
    qr_b64 = data.get("qr_png_base64") or data.get("qr_card_png_base64") or ""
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
    cap = (
        f"💳 <b>ABA KHQR · Pech</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 ចំនួន: <b>${amount:.2f}</b>\n"
        f"🔖 <code>{payment_id or dep_id}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📱 ស្កេន QR តាម App ធនាគារ (ABA / KHQR)\n"
        f"⏱ បង់រួច Balance ចូលស្វ័យប្រវត្តិ"
    )
    photo_sent = False
    try:
        if isinstance(qr_b64, str) and qr_b64 and not str(qr_b64).startswith("http"):
            raw = qr_b64
            if "," in raw and str(raw).startswith("data:"):
                raw = raw.split(",", 1)[1]
            import base64 as _b64
            blob = _b64.b64decode(raw)
            bot.send_photo(uid, blob, caption=cap, parse_mode="HTML")
            photo_sent = True
    except Exception as e:
        logger.warning("[pech] photo b64: %s", e)
    if not photo_sent and qr_data:
        try:
            import qrcode as _qr
            img = _qr.make(str(qr_data))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            bot.send_photo(uid, buf, caption=cap, parse_mode="HTML")
            photo_sent = True
        except Exception as e:
            logger.warning("[pech] qrcode: %s", e)
    if not photo_sent:
        bot.send_message(uid, cap, parse_mode="HTML")
    try:
        pnotify(
            f"🆕 <b>QR Pech</b>\n👤 <code>{uid_str}</code>\n💵 ${amount:.2f}\n🔖 <code>{payment_id}</code>"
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
