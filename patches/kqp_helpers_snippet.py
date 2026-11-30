# ── KHQR PAY (khqrpay.site) — ABA / Bakong ──
KQP_API_KEY = os.getenv("KQP_API_KEY", "") or os.getenv("KHQRPAY_SITE_KEY", "")
KQP_RAIL = os.getenv("KQP_RAIL", "aba")
KQP_CFG_FILE = _dpath("smm_kqp.json")
kqp_cfg = _load(KQP_CFG_FILE, {"key": "", "rail": "aba", "webhook": "", "enabled": True})
if KQP_API_KEY and not (kqp_cfg.get("key") or "").strip():
    kqp_cfg["key"] = KQP_API_KEY
if KQP_RAIL and not (kqp_cfg.get("rail") or "").strip():
    kqp_cfg["rail"] = KQP_RAIL
try:
    if kqp_cfg.get("key"):
        _save(KQP_CFG_FILE, kqp_cfg)
except Exception:
    pass

_kqp_mod = None
try:
    import khqrpay_site as _kqp_mod
except Exception as _ke:
    logger.warning("[kqp] import failed: %s", _ke)

def _kqp_cfg():
    return kqp_cfg if isinstance(kqp_cfg, dict) else {}

def has_kqp():
    if not _kqp_mod:
        return False
    try:
        return bool(_kqp_mod.ready(_kqp_cfg()))
    except Exception:
        return False

def is_kqp_enabled():
    """Toggle only — show in deposit picker even before key is set."""
    return bool(is_pay_method_enabled("kqp"))

_last_kqp_error = ""

def _kqp_create(uid, amount):
    global _last_kqp_error
    _last_kqp_error = ""
    if not _kqp_mod:
        _last_kqp_error = "kqp module missing"
        return None
    try:
        return _kqp_mod.create_payment(float(amount), _kqp_cfg())
    except Exception as e:
        _last_kqp_error = str(e)
        logger.warning("[kqp] create: %s", e)
        return None

def _kqp_check(payment_id):
    if not _kqp_mod:
        return False
    try:
        data = _kqp_mod.check_payment(str(payment_id or ""), _kqp_cfg())
        return bool(_kqp_mod.is_paid(data))
    except Exception as e:
        logger.debug("[kqp] check: %s", e)
        return False

def _send_deposit_qr_kqp(uid, amount, promo_code_name=None, bonus=0.0, promo_bonus=0.0, auto_bonus=0.0):
    uid_str = str(uid)
    amount = float(amount)
    _gen_msg = None
    try:
        _gen_msg = bot.send_message(uid, "⏳ កំពុងបង្កើត QR (ABA KHQR)…")
    except Exception:
        pass
    data = _kqp_create(uid, amount)
    if _gen_msg:
        try:
            bot.delete_message(uid, _gen_msg.message_id)
        except Exception:
            pass
    if not data:
        bot.send_message(
            uid,
            f"❌ មិនអាចបង្កើត QR បាន\n<code>{_last_kqp_error or 'unknown'}</code>\n"
            "Admin → 💳 KHQR PAY · បំពេញ API Key (+ ABA/Bakong ក្នុង dashboard)",
            parse_mode="HTML",
            reply_markup=main_kb(uid),
        )
        return
    payment_id = str(data.get("id") or data.get("payment_id") or "")
    qr_image = data.get("qr_image") or ""
    qr_raw = data.get("qr") or data.get("qr_string") or data.get("qr_data") or ""
    checkout = data.get("checkout_url") or ""
    aba_deeplink = data.get("aba_deeplink") or data.get("aba_deeplink_android") or ""
    exp = data.get("expires_at") or ""
    dep_id = f"kqp_{payment_id or int(time.time())}"
    smm_deps[dep_id] = {
        "uid": uid_str,
        "amount": amount,
        "status": "pending",
        "method": "kqp",
        "reference": payment_id,
        "ts": time.time(),
        "promo": promo_code_name,
        "bonus": float(bonus or 0) + float(promo_bonus or 0) + float(auto_bonus or 0),
        "promo_bonus": float(promo_bonus or 0),
        "auto_bonus": float(auto_bonus or 0),
    }
    _save(SMM_DEP_FILE, smm_deps)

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

    kb_pay = None
    try:
        aba_https = None
        link_src = aba_deeplink or qr_raw or ""
        if link_src and "_aba_mobile_https_link" in globals():
            aba_https = _aba_mobile_https_link(link_src)
        if not aba_https and qr_raw and "_aba_mobile_https_link" in globals():
            aba_https = _aba_mobile_https_link(str(qr_raw))
        if aba_https and str(aba_https).startswith("http"):
            kb_pay = InlineKeyboardMarkup()
            try:
                kb_pay.add(InlineKeyboardButton("🏦 OPEN ABA Mobile", url=str(aba_https), color="active"))
            except TypeError:
                kb_pay.add(InlineKeyboardButton("🏦 OPEN ABA Mobile", url=str(aba_https)))
        if checkout and str(checkout).startswith("http"):
            if kb_pay is None:
                kb_pay = InlineKeyboardMarkup()
            try:
                kb_pay.add(InlineKeyboardButton("🌐 បើក Checkout", url=str(checkout), color="primary"))
            except TypeError:
                kb_pay.add(InlineKeyboardButton("🌐 បើក Checkout", url=str(checkout)))
    except Exception as e:
        logger.debug("[kqp] buttons: %s", e)

    photo_sent = False
    # data-URI image from API
    try:
        if isinstance(qr_image, str) and qr_image.startswith("data:image"):
            import base64 as _b64
            raw = qr_image.split(",", 1)[-1]
            blob = _b64.b64decode(raw)
            bot.send_photo(uid, blob, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
            photo_sent = True
        elif isinstance(qr_image, str) and qr_image.startswith("http"):
            bot.send_photo(uid, qr_image, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
            photo_sent = True
    except Exception as e:
        logger.warning("[kqp] photo: %s", e)

    if not photo_sent and qr_raw:
        try:
            fn = globals().get("_build_qr_image") or globals().get("build_qr_image")
            if fn:
                buf = fn(str(qr_raw), amount=amount, ref=payment_id or dep_id, label="ABA KHQR")
                if hasattr(buf, "seek"):
                    buf.seek(0)
                bot.send_photo(uid, buf, caption=cap, parse_mode="HTML", reply_markup=kb_pay)
                photo_sent = True
        except Exception as e:
            logger.warning("[kqp] card: %s", e)

    if not photo_sent:
        bot.send_message(uid, cap, parse_mode="HTML", reply_markup=kb_pay)

    try:
        pnotify(
            f"🆕 <b>QR (ABA KHQR · KHQR PAY)</b>\n👤 <code>{uid_str}</code>\n"
            f"💵 ${amount:.2f}\n🔖 <code>{payment_id}</code>"
        )
    except Exception:
        pass

    def _checker(ref):
        d = smm_deps.get(dep_id) or {}
        return _kqp_check(d.get("reference") or payment_id)

    try:
        threading.Thread(
            target=_watch_deposit,
            args=(uid, uid_str, dep_id, amount, payment_id or dep_id),
            kwargs={"checker": _checker},
            daemon=True,
        ).start()
    except Exception as e:
        logger.warning("[kqp] watch: %s", e)
