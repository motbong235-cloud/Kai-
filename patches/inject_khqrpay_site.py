#!/usr/bin/env python3
"""Inject KHQR PAY (khqrpay.site) deposit + admin config into kaijaklike_bot.py"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "kaijaklike_bot.py"
HELPERS = (ROOT / "patches" / "kqp_helpers_snippet.py").read_text(encoding="utf-8")


def main():
    src = BOT.read_text(encoding="utf-8")
    if "def _send_deposit_qr_kqp(" in src:
        print("[inject_kqp] already — refresh admin UI")
        inject_admin(src)
        return

    # paytoggle default
    for needle, repl in [
        (
            '"pech_enabled": True}',
            '"pech_enabled": True, "kqp_enabled": True}',
        ),
        (
            '"rielpay_enabled": True}',
            '"rielpay_enabled": True, "kqp_enabled": True}',
        ),
    ]:
        if needle in src and "kqp_enabled" not in src:
            src = src.replace(needle, repl, 1)
            print("[inject_kqp] toggle")
            break

    # labels
    if '"kqp"' not in src[src.find("PAY_METHOD_LABELS"): src.find("PAY_METHOD_LABELS") + 200]:
        if '"pech": "💳 ABA KHQR"' in src:
            src = src.replace(
                '"pech": "💳 ABA KHQR"',
                '"pech": "💳 ABA KHQR", "kqp": "💳 KHQR PAY"',
                1,
            )
        elif '"rielpay": "💳 ABA PayWay"}' in src:
            src = src.replace(
                '"rielpay": "💳 ABA PayWay"}',
                '"rielpay": "💳 ABA PayWay", "kqp": "💳 KHQR PAY"}',
                1,
            )
        print("[inject_kqp] labels")

    # status configured
    old_st = (
        '        elif method == "pech":\n'
        '            configured = has_pech()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    new_st = (
        '        elif method == "pech":\n'
        '            configured = has_pech()\n'
        '        elif method == "kqp":\n'
        '            configured = has_kqp()\n'
        '        else:\n'
        '            configured = has_khpay()'
    )
    if old_st in src:
        src = src.replace(old_st, new_st, 1)
        print("[inject_kqp] status")
    else:
        old_st2 = (
            '        elif method == "rielpay":\n'
            '            configured = has_rielpay()\n'
            '        else:\n'
            '            configured = has_khpay()'
        )
        new_st2 = (
            '        elif method == "rielpay":\n'
            '            configured = has_rielpay()\n'
            '        elif method == "kqp":\n'
            '            configured = has_kqp()\n'
            '        else:\n'
            '            configured = has_khpay()'
        )
        if old_st2 in src:
            src = src.replace(old_st2, new_st2, 1)
            print("[inject_kqp] status2")

    # helpers insert
    if '_last_rielpay_error = ""' in src:
        src = src.replace('_last_rielpay_error = ""', HELPERS.rstrip() + '\n\n_last_rielpay_error = ""', 1)
        print("[inject_kqp] helpers")
    elif "bot.infinity_polling" in src:
        src = src.replace("bot.infinity_polling", HELPERS.rstrip() + "\n\nbot.infinity_polling", 1)

    # pech_ok / kqp_ok
    if "pech_ok     = has_pech()" in src and "kqp_ok" not in src:
        src = src.replace(
            "pech_ok     = has_pech() and is_pech_enabled()",
            "pech_ok     = has_pech() and is_pech_enabled()\n    kqp_ok      = is_kqp_enabled()  # show picker even without key yet",
            1,
        )
        print("[inject_kqp] kqp_ok")
    elif 'rielpay_ok  = has_rielpay()' in src and "kqp_ok" not in src:
        src = src.replace(
            'rielpay_ok  = has_rielpay() and is_pay_method_enabled("rielpay")',
            'rielpay_ok  = has_rielpay() and is_pay_method_enabled("rielpay")\n    kqp_ok      = is_kqp_enabled()  # show picker even without key yet',
            1,
        )
        print("[inject_kqp] kqp_ok2")

    # method list
    if "if pech_ok:" in src and '("kqp"' not in src:
        src = src.replace(
            'if pech_ok:    available.append(("pech", "💳 ABA KHQR · Auto", "primary"))',
            'if pech_ok:    available.append(("pech", "💳 ABA KHQR · Auto", "primary"))\n'
            '        if kqp_ok:     available.append(("kqp", "💳 KHQR PAY · Auto", "primary"))',
            1,
        )
        print("[inject_kqp] list")
    elif 'if rielpay_ok:' in src and '("kqp"' not in src:
        src = src.replace(
            'if rielpay_ok:  available.append(("rielpay", "💳 ABA PayWay · Auto QR", "primary"))',
            'if rielpay_ok:  available.append(("rielpay", "💳 ABA PayWay · Auto QR", "primary"))\n'
            '        if kqp_ok:     available.append(("kqp", "💳 KHQR PAY · Auto", "primary"))',
            1,
        )
        print("[inject_kqp] list2")

    # deposit route
    marker = '    if method == "pech":\n        _send_deposit_qr_pech'
    if marker in src and 'method == "kqp"' not in src:
        src = src.replace(
            marker,
            '    if method == "kqp":\n'
            '        _send_deposit_qr_kqp(uid, amount, promo_code_name=promo_code_name, bonus=bonus,\n'
            '                             promo_bonus=promo_bonus, auto_bonus=auto_bonus)\n'
            '        return\n' + marker,
            1,
        )
        print("[inject_kqp] route")
    elif '    if method == "rielpay":\n        _send_deposit_qr_rielpay' in src and 'method == "kqp"' not in src:
        src = src.replace(
            '    if method == "rielpay":\n        _send_deposit_qr_rielpay',
            '    if method == "kqp":\n'
            '        _send_deposit_qr_kqp(uid, amount, promo_code_name=promo_code_name, bonus=bonus,\n'
            '                             promo_bonus=promo_bonus, auto_bonus=auto_bonus)\n'
            '        return\n'
            '    if method == "rielpay":\n        _send_deposit_qr_rielpay',
            1,
        )
        print("[inject_kqp] route2")

    if '"pech": "Pech ABA KHQR"' in src or '"pech": "ABA KHQR"' in src:
        if '"kqp":' not in src[src.find('"camrapid"'): src.find('"camrapid"') + 400]:
            src = src.replace(
                '"pech": "ABA KHQR",',
                '"pech": "ABA KHQR",\n                "kqp": "KHQR PAY",',
                1,
            )

    # force method list + deposit route
    if 'available.append(("kqp"' not in src and 'if pech_ok:' in src:
        src = src.replace(
            'if pech_ok:    available.append(("pech", "💳 ABA KHQR · Auto", "primary"))',
            'if pech_ok:    available.append(("pech", "💳 ABA KHQR · Auto", "primary"))\n'
            '        if kqp_ok:     available.append(("kqp", "💳 KHQR PAY · Auto", "primary"))',
            1,
        )
        print("[inject_kqp] list-force")
    if 'method == "kqp":\n        _send_deposit_qr_kqp' not in src and 'if method == "pech":' in src:
        src = src.replace(
            '    if method == "pech":\n        _send_deposit_qr_pech',
            '    if method == "kqp":\n'
            '        _send_deposit_qr_kqp(uid, amount, promo_code_name=promo_code_name, bonus=bonus,\n'
            '                             promo_bonus=promo_bonus, auto_bonus=auto_bonus)\n'
            '        return\n'
            '    if method == "pech":\n        _send_deposit_qr_pech',
            1,
        )
        print("[inject_kqp] route-force")
    BOT.write_text(src, encoding="utf-8")
    print("[inject_kqp] core done")
    inject_admin(BOT.read_text(encoding="utf-8"))


def inject_admin(src: str):
    changed = False
    # settings button
    if 'KeyboardButton("💳 KHQR PAY"' not in src:
        if 'KeyboardButton("💠 Pech ABA KHQR"' in src:
            src = src.replace(
                'kb.row(KeyboardButton("💠 Pech ABA KHQR", color="progress"))',
                'kb.row(KeyboardButton("💠 Pech ABA KHQR", color="progress"),\n'
                '           KeyboardButton("💳 KHQR PAY", color="progress"))',
                1,
            )
            changed = True
            print("[inject_kqp] settings btn")
        elif 'KeyboardButton("🔑 RielPay API (ABA)"' in src:
            src = src.replace(
                'kb.row(KeyboardButton("🔑 RielPay API (ABA)", color="progress"),\n'
                '           KeyboardButton("🔀 វិធីទូទាត់", color="progress"))',
                'kb.row(KeyboardButton("🔑 RielPay API (ABA)", color="progress"),\n'
                '           KeyboardButton("🔀 វិធីទូទាត់", color="progress"))\n'
                '    kb.row(KeyboardButton("💳 KHQR PAY", color="progress"))',
                1,
            )
            changed = True
            print("[inject_kqp] settings btn2")

    # text open panel
    if 'text == "💳 KHQR PAY"' not in src:
        needle = '        if text == "💠 Pech ABA KHQR":'
        block = '''        if text == "💳 KHQR PAY":
            cfg = kqp_cfg if isinstance(kqp_cfg, dict) else {}
            key = (cfg.get("key") or "").strip()
            rail = (cfg.get("rail") or "aba").strip().lower()
            masked = (key[:6] + "…" + key[-4:]) if len(key) > 12 else (key or "—")
            kb = InlineKeyboardMarkup()
            kb.row(
                InlineKeyboardButton("🔑 កំណត់ API Key", callback_data="set_kqp:key", color="primary"),
            )
            kb.row(
                InlineKeyboardButton("ABA rail", callback_data="set_kqp:rail_aba", color="active" if rail == "aba" else "primary"),
                InlineKeyboardButton("Bakong rail", callback_data="set_kqp:rail_bakong", color="active" if rail == "bakong" else "primary"),
            )
            kb.row(
                InlineKeyboardButton("🗑 លុប Key", callback_data="set_kqp:clear", color="danger"),
            )
            bot.send_message(
                uid,
                "💳 <b>KHQR PAY</b> · khqrpay.site\\n"
                "━━━━━━━━━━━━━━━━━━\\n"
                f"🔑 Key: <code>{masked}</code>\\n"
                f"🛤 Rail: <b>{rail.upper()}</b>\\n"
                f"📡 Ready: <b>{'✅' if has_kqp() else '❌'}</b>\\n"
                "━━━━━━━━━━━━━━━━━━\\n"
                "Dashboard: ដាក់ ABA PayWay link / Bakong ID លើ key មុន\\n"
                "Docs: https://khqrpay.site/docs",
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
'''
        if needle in src:
            src = src.replace(needle, block + needle, 1)
            changed = True
            print("[inject_kqp] text panel")
        else:
            needle2 = '        if text == "🔑 RielPay API (ABA)":'
            if needle2 in src:
                src = src.replace(needle2, block + needle2, 1)
                changed = True
                print("[inject_kqp] text panel2")

    # callbacks
    if 'startswith("set_kqp:")' not in src:
        cb = r'''
@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("set_kqp:"))
def cb_set_kqp(call):
    uid = call.message.chat.id
    if uid != ADMIN_ID:
        bot.answer_callback_query(call.id, "🚫"); return
    action = call.data.split(":", 1)[1]
    if not isinstance(kqp_cfg, dict):
        return
    if action == "clear":
        kqp_cfg["key"] = ""
        _save(KQP_CFG_FILE, kqp_cfg)
        bot.answer_callback_query(call.id, "✅ លុប Key")
        bot.send_message(uid, "✅ KHQR PAY Key លុបហើយ", reply_markup=admin_settings_kb())
        return
    if action == "rail_aba":
        kqp_cfg["rail"] = "aba"
        _save(KQP_CFG_FILE, kqp_cfg)
        bot.answer_callback_query(call.id, "✅ ABA")
        bot.send_message(uid, "✅ Rail = <b>ABA</b>", parse_mode="HTML", reply_markup=admin_settings_kb())
        return
    if action == "rail_bakong":
        kqp_cfg["rail"] = "bakong"
        _save(KQP_CFG_FILE, kqp_cfg)
        bot.answer_callback_query(call.id, "✅ Bakong")
        bot.send_message(uid, "✅ Rail = <b>Bakong</b>", parse_mode="HTML", reply_markup=admin_settings_kb())
        return
    if action == "key":
        waiting[uid] = "set_kqp_key"
        bot.answer_callback_query(call.id)
        bot.send_message(
            uid,
            "🔑 <b>ផ្ញើ KHQR PAY API Key</b>\n"
            "ពី https://khqrpay.site/dashboard\n"
            "ឧ. <code>sk_live_…</code>\n"
            "➖ ផ្ញើ <code>-</code> ដើម្បីលុប",
            parse_mode="HTML",
            reply_markup=cancel_kb(),
        )
        return

'''
        mark = '@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("set_pech:"))'
        if mark in src:
            src = src.replace(mark, cb + "\n" + mark, 1)
            changed = True
            print("[inject_kqp] callbacks")
        else:
            mark2 = '@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("set_rielpay:"))'
            if mark2 in src:
                src = src.replace(mark2, cb + "\n" + mark2, 1)
                changed = True
                print("[inject_kqp] callbacks2")

    # waiting steps
    if 'step == "set_kqp_key"' not in src:
        step_block = r'''
        if step == "set_kqp_key" or (isinstance(step, dict) and step.get("step") == "set_kqp_key"):
            waiting.pop(uid, None)
            if not isinstance(kqp_cfg, dict):
                return
            if text.strip() == "-":
                kqp_cfg["key"] = ""
                _save(KQP_CFG_FILE, kqp_cfg)
                bot.send_message(uid, "✅ KHQR PAY Key លុបហើយ", reply_markup=admin_settings_kb())
            else:
                k = text.strip()
                if len(k) < 8:
                    bot.send_message(uid, "❌ Key ខ្លីពេក", reply_markup=admin_settings_kb()); return
                kqp_cfg["key"] = k
                _save(KQP_CFG_FILE, kqp_cfg)
                masked = k[:6] + "…" + k[-4:] if len(k) > 12 else k
                bot.send_message(uid, f"✅ KHQR PAY Key រក្សាទុក!\n<code>{masked}</code>\n\nDashboard: ភ្ជាប់ ABA link / Bakong ID លើ key", parse_mode="HTML", reply_markup=admin_settings_kb())
            return
'''
        for mark2 in ('if step == "set_pech_key"', 'if step == "set_rielpay_key"'):
            if mark2 in src:
                i = src.find(mark2)
                i = src.rfind("\n", 0, i) + 1
                src = src[:i] + step_block + "\n" + src[i:]
                changed = True
                print("[inject_kqp] waiting")
                break

    # Finance submenu
    fin = 'def admin_finance_kb():\n    """Wallet / deposit / bonus submenu."""\n    kb = ReplyKeyboardMarkup(resize_keyboard=True)'
    if fin in src and 'KeyboardButton("💳 KHQR PAY"' not in src[src.find('def admin_finance_kb'):src.find('def admin_finance_kb')+600]:
        src = src.replace(
            fin,
            fin + '\n    kb.row(KeyboardButton("💳 KHQR PAY", color="progress"))',
            1,
        )
        changed = True
        print("[inject_kqp] finance menu")

    if changed:
        BOT.write_text(src, encoding="utf-8")
        print("[inject_kqp] admin saved")
    else:
        # still write if core already wrote
        BOT.write_text(src, encoding="utf-8")
        print("[inject_kqp] admin no-op")


if __name__ == "__main__":
    main()
