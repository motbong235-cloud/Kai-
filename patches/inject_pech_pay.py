#!/usr/bin/env python3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "kaijaklike_bot.py"
HELPERS = (ROOT / "patches" / "pech_helpers_snippet.py").read_text(encoding="utf-8")

def main():
    src = BOT.read_text(encoding="utf-8")
    if "def _send_deposit_qr_pech(" in src:
        print("[inject_pech] already")
        return
    if '"rielpay_enabled": True}' in src and "pech_enabled" not in src:
        src = src.replace('"rielpay_enabled": True}', '"rielpay_enabled": True, "pech_enabled": True}', 1)
        print("[inject_pech] toggle")
    old_lab = 'PAY_METHOD_LABELS = {"aba": "💳 ABA PayWay (KS)", "khpay": "💠 KHPAY", "rielpay": "💳 ABA PayWay"}  # rielpay = user-facing ABA'
    new_lab = 'PAY_METHOD_LABELS = {"aba": "💳 ABA PayWay (KS)", "khpay": "💠 KHPAY", "rielpay": "💳 ABA PayWay", "pech": "💠 Pech ABA KHQR"}  # pech'
    if old_lab in src:
        src = src.replace(old_lab, new_lab, 1)
        print("[inject_pech] labels")
    old_st = (
        '        elif method == "rielpay":\n'
        '            configured = has_rielpay()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    new_st = (
        '        elif method == "rielpay":\n'
        '            configured = has_rielpay()\n'
        '        elif method == "pech":\n'
        '            configured = has_pech()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    if old_st in src:
        src = src.replace(old_st, new_st, 1)
        print("[inject_pech] status")
    if '_last_rielpay_error = ""' in src:
        src = src.replace('_last_rielpay_error = ""', HELPERS.rstrip() + '\n\n_last_rielpay_error = ""', 1)
        print("[inject_pech] helpers")
    riel_ok = 'rielpay_ok  = has_rielpay() and is_pay_method_enabled("rielpay")'
    if riel_ok in src and "pech_ok" not in src:
        src = src.replace(riel_ok, riel_ok + '\n    pech_ok     = has_pech() and is_pech_enabled()', 1)
        print("[inject_pech] pech_ok")
    needle = 'if rielpay_ok:  available.append(("rielpay", "💳 ABA PayWay · Auto QR", "primary"))'
    if needle in src and '("pech"' not in src[src.find(needle):src.find(needle)+250]:
        src = src.replace(
            needle,
            needle + '\n        if pech_ok:    available.append(("pech", "💠 Pech ABA KHQR · Auto", "primary"))',
            1,
        )
        print("[inject_pech] list")
    marker = '    if method == "rielpay":\n        _send_deposit_qr_rielpay'
    # only in deposit process - first occurrence after cooldown is fine
    if marker in src:
        # avoid double
        if 'if method == "pech":\n        _send_deposit_qr_pech' not in src:
            src = src.replace(
                marker,
                '    if method == "pech":\n'
                '        _send_deposit_qr_pech(uid, amount, promo_code_name=promo_code_name, bonus=bonus,\n'
                '                              promo_bonus=promo_bonus, auto_bonus=auto_bonus)\n'
                '        return\n' + marker,
                1,
            )
            print("[inject_pech] route")
    if '"camrapid": "CamRapidPay KHQR",' in src and '"pech": "Pech ABA KHQR"' not in src:
        src = src.replace(
            '"camrapid": "CamRapidPay KHQR",',
            '"camrapid": "CamRapidPay KHQR",\n                "pech": "Pech ABA KHQR",',
            1,
        )
    BOT.write_text(src, encoding="utf-8")
    print("[inject_pech] done")


# --- admin UI for Pech (run after helpers if needed) ---
def inject_pech_admin():
    src = BOT.read_text(encoding="utf-8")
    changed = False

    # Button on settings keyboard
    old_row = '''    kb.row(KeyboardButton("🔑 RielPay API (ABA)", color="progress"),
           KeyboardButton("🔀 វិធីទូទាត់", color="progress"))'''
    new_row = '''    kb.row(KeyboardButton("🔑 RielPay API (ABA)", color="progress"),
           KeyboardButton("🔀 វិធីទូទាត់", color="progress"))
    kb.row(KeyboardButton("💠 Pech ABA KHQR", color="progress"))'''
    if old_row in src and "Pech ABA KHQR" not in src[src.find("def admin_settings_kb"):src.find("def admin_settings_kb")+900]:
        src = src.replace(old_row, new_row, 1)
        changed = True
        print("[inject_pech] settings button")

    # Text handler open panel
    if 'text == "💠 Pech ABA KHQR"' not in src:
        needle = '        if text == "🔑 RielPay API (ABA)":'
        block = '''        if text == "💠 Pech ABA KHQR":
            cfg = pech_cfg if isinstance(pech_cfg, dict) else {}
            key = (cfg.get("key") or "").strip()
            link = (cfg.get("payway_link") or "").strip()
            masked = (key[:6] + "…" + key[-4:]) if len(key) > 12 else (key or "—")
            link_show = (link[:40] + "…") if len(link) > 42 else (link or "—")
            kb = InlineKeyboardMarkup()
            kb.row(
                InlineKeyboardButton("🔑 កំណត់ API Key", callback_data="set_pech:key", color="primary"),
                InlineKeyboardButton("🔗 កំណត់ PayWay Link", callback_data="set_pech:link", color="primary"),
            )
            kb.row(
                InlineKeyboardButton("🗑 លុប Key", callback_data="set_pech:clear_key", color="danger"),
                InlineKeyboardButton("🗑 លុប Link", callback_data="set_pech:clear_link", color="danger"),
            )
            bot.send_message(
                uid,
                "💠 <b>Pech Chhean · ABA KHQR</b>\\n"
                "━━━━━━━━━━━━━━━━━━\\n"
                f"🔑 Key: <code>{masked}</code>\\n"
                f"🔗 Link: <code>{link_show}</code>\\n"
                f"📡 Ready: <b>{'✅' if has_pech() else '❌'}</b>\\n"
                "━━━━━━━━━━━━━━━━━━\\n"
                "API: pech-chhean.com/api/aba/v1/payments/",
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
''' + needle
        if needle in src:
            src = src.replace(needle, block, 1)
            changed = True
            print("[inject_pech] text open panel")

    # Callback handler
    if 'startswith("set_pech:")' not in src:
        cb = r'''
@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("set_pech:"))
def cb_set_pech(call):
    uid = call.message.chat.id
    if uid != ADMIN_ID:
        bot.answer_callback_query(call.id, "🚫"); return
    action = call.data.split(":", 1)[1]
    if not isinstance(pech_cfg, dict):
        pass  # pech_cfg is module-level dict
    if action == "clear_key":
        pech_cfg["key"] = ""
        _save(PECH_CFG_FILE, pech_cfg)
        bot.answer_callback_query(call.id, "✅ លុប Key")
        bot.send_message(uid, "✅ Pech API Key លុបហើយ", reply_markup=admin_settings_kb())
        return
    if action == "clear_link":
        pech_cfg["payway_link"] = ""
        _save(PECH_CFG_FILE, pech_cfg)
        bot.answer_callback_query(call.id, "✅ លុប Link")
        bot.send_message(uid, "✅ Pech PayWay Link លុបហើយ", reply_markup=admin_settings_kb())
        return
    if action == "key":
        waiting[uid] = "set_pech_key"
        bot.answer_callback_query(call.id)
        bot.send_message(
            uid,
            "🔑 <b>ផ្ញើ Pech API Key</b>\n"
            "Bearer token ពី pech-chhean.com\n"
            "➖ ផ្ញើ <code>-</code> ដើម្បីលុប",
            parse_mode="HTML",
            reply_markup=cancel_kb(),
        )
        return
    if action == "link":
        waiting[uid] = "set_pech_link"
        bot.answer_callback_query(call.id)
        bot.send_message(
            uid,
            "🔗 <b>ផ្ញើ ABA PayWay receiving link</b>\n"
            "ត្រូវចាប់ផ្ដើមด้วย <code>https://</code>\n"
            "➖ ផ្ញើ <code>-</code> ដើម្បីលុប",
            parse_mode="HTML",
            reply_markup=cancel_kb(),
        )
        return

'''
        # insert before set_rielpay callback
        mark = '@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("set_rielpay:"))'
        if mark in src:
            src = src.replace(mark, cb + "\n" + mark, 1)
            changed = True
            print("[inject_pech] callbacks")

    # Waiting steps in admin section
    if 'step == "set_pech_key"' not in src:
        step_block = r'''
        if step == "set_pech_key" or (isinstance(step, dict) and step.get("step") == "set_pech_key"):
            waiting.pop(uid, None)
            if not isinstance(pech_cfg, dict):
                return
            if text.strip() == "-":
                pech_cfg["key"] = ""
                _save(PECH_CFG_FILE, pech_cfg)
                bot.send_message(uid, "✅ Pech API Key លុបហើយ", reply_markup=admin_settings_kb())
            else:
                k = text.strip()
                if len(k) < 8:
                    bot.send_message(uid, "❌ Key ខ្លីពេក", reply_markup=admin_settings_kb()); return
                pech_cfg["key"] = k
                _save(PECH_CFG_FILE, pech_cfg)
                masked = k[:6] + "…" + k[-4:] if len(k) > 12 else k
                bot.send_message(uid, f"✅ Pech API Key រក្សាទុក!\n<code>{masked}</code>", parse_mode="HTML", reply_markup=admin_settings_kb())
            return
        if step == "set_pech_link" or (isinstance(step, dict) and step.get("step") == "set_pech_link"):
            waiting.pop(uid, None)
            if not isinstance(pech_cfg, dict):
                return
            if text.strip() == "-":
                pech_cfg["payway_link"] = ""
                _save(PECH_CFG_FILE, pech_cfg)
                bot.send_message(uid, "✅ Pech PayWay Link លុបហើយ", reply_markup=admin_settings_kb())
            else:
                link = text.strip()
                if not link.startswith("http"):
                    bot.send_message(uid, "❌ ត្រូវជា HTTPS link", reply_markup=admin_settings_kb()); return
                pech_cfg["payway_link"] = link
                _save(PECH_CFG_FILE, pech_cfg)
                bot.send_message(uid, f"✅ Pech PayWay Link រក្សាទុក!\n<code>{link[:60]}</code>", parse_mode="HTML", reply_markup=admin_settings_kb())
            return
'''
        # place near set_rielpay_key step
        mark2 = 'if step == "set_rielpay_key"'
        if mark2 in src:
            # find start of that if
            i = src.find(mark2)
            # go back to line start
            i = src.rfind('\n', 0, i) + 1
            src = src[:i] + step_block + "\n" + src[i:]
            changed = True
            print("[inject_pech] waiting steps")

    if changed:
        BOT.write_text(src, encoding="utf-8")
        print("[inject_pech] admin UI saved")
    else:
        print("[inject_pech] admin UI no changes")

_old_main = main
def main():
    _old_main()
    inject_pech_admin()

if __name__ == "__main__":
    main()
