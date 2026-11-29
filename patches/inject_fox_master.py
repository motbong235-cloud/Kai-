#!/usr/bin/env python3
"""Inject Fox (Game Topup) admin menu + handlers into kaijaklike_bot.py at build time."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "kaijaklike_bot.py"
MARKER = "# === FOX RESELLER MASTER INJECT ==="

INJECT = r'''
# === FOX RESELLER MASTER INJECT ===
try:
    import fox_integration as _fox_mod
except Exception:
    _fox_mod = None

def _fox_load_cfg():
    global fox_cfg
    try:
        if _fox_mod is None:
            return {}
        cfg = _fox_mod.load_fox_cfg(DATA_DIR, _load)
        fox_cfg = cfg
        return cfg
    except Exception as e:
        try:
            logger.warning("[fox] load cfg: %s", e)
        except Exception:
            pass
        return {}

def _fox_save_cfg(cfg):
    global fox_cfg
    fox_cfg = cfg
    if _fox_mod:
        _fox_mod.save_fox_cfg(DATA_DIR, cfg, _save)

# ensure global
try:
    fox_cfg
except NameError:
    fox_cfg = {}
fox_cfg = _fox_load_cfg() or fox_cfg or {}


def _fox_apply_markup_and_reprice(uid, v):
    """Save markup % and reprice ALL Fox services.
    Cost source priority: fox_cost → live API reseller_price → reverse from current price.
    """
    cfg = _fox_load_cfg()
    try:
        old_m = float(cfg.get("markup_pct") or 15)
    except Exception:
        old_m = 15.0
    v = float(v)
    cfg["markup_pct"] = v
    _fox_save_cfg(cfg)
    _game_cache = {}

    def _item_cost(it):
        for k in ("reseller_price", "price", "cost", "amount", "rate"):
            if it.get(k) is not None:
                try:
                    c = float(it.get(k))
                    if c > 0:
                        return c
                except Exception:
                    pass
        return None

    def _live_cost(s):
        gcode = str(s.get("fox_game_code") or "")
        icode = str(s.get("fox_item_code") or "")
        if not gcode or not icode or not _fox_mod:
            return None
        try:
            if not _fox_mod.fox_ready(cfg):
                return None
            if gcode not in _game_cache:
                _game_cache[gcode] = _fox_mod.fox_game_detail(cfg, gcode) or {}
            detail = _game_cache[gcode]
            items = detail.get("items") or detail.get("packages") or detail.get("products") or detail.get("game_items") or []
            for it in items:
                code = str(it.get("code") or it.get("id") or it.get("item_code") or it.get("game_item_id") or "")
                if code == icode or str(it.get("id") or "") == icode:
                    return _item_cost(it)
        except Exception as e:
            try:
                logger.warning("[fox reprice live] %s", e)
            except Exception:
                pass
        return None

    updated = 0
    samples = []
    for slug, s in list(smm_services.items()):
        if not isinstance(s, dict):
            continue
        is_fox = bool(
            s.get("fox") or s.get("provider_id") == "fox" or s.get("fox_game_code")
            or s.get("fox_item_code") or str(slug).startswith("fox_")
        )
        if not is_fox:
            continue
        cost = None
        try:
            if s.get("fox_cost") is not None:
                cost = float(s.get("fox_cost"))
        except Exception:
            cost = None
        if cost is None or cost <= 0:
            cost = _live_cost(s)
        if cost is None or cost <= 0:
            # reverse from current sell price using previous markup
            try:
                cur = float(s.get("flat_price") or s.get("price") or 0)
            except Exception:
                cur = 0.0
            if cur > 0 and old_m > -100:
                cost = cur / (1.0 + old_m / 100.0)
        if cost is None or cost <= 0:
            continue
        try:
            if _fox_mod:
                new_price = float(_fox_mod.sell_price(cost, v))
            else:
                new_price = float(cost) * (1.0 + v / 100.0)
        except Exception:
            new_price = float(cost) * (1.0 + v / 100.0)
        try:
            new_price = _ceil_price_2(new_price)
        except Exception:
            try:
                import math
                new_price = math.ceil(new_price * 100 - 1e-12) / 100.0
            except Exception:
                new_price = round(new_price + 0.004999, 2)
        old_p = s.get("flat_price") or s.get("price")
        s["fox_cost"] = float(cost)
        s["flat_price"] = float(new_price)
        s["price"] = float(new_price)
        s["fox"] = True
        s["provider_id"] = "fox"
        smm_services[slug] = s
        updated += 1
        if len(samples) < 5:
            samples.append(f"• {s.get('label', slug)[:28]}: ${old_p} → <b>${new_price:.2f}</b>")
    if updated:
        _save(SMM_SVC_FILE, smm_services)
    try:
        logger.info("[fox reprice] markup=%s updated=%s", v, updated)
    except Exception:
        pass
    return updated, samples


def admin_fox_kb():
    """Admin submenu — Game Topup (Fox reseller)."""
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(KeyboardButton("🎮 បញ្ជី Game Fox", color="active"),
           KeyboardButton("➕ បន្ថែម Game Fox", color="active"))
    kb.row(KeyboardButton("💰 Fox Balance", color="active"),
           KeyboardButton("💹 Fox Markup %", color="progress"))
    kb.row(KeyboardButton("📋 Service Fox របស់ខ្ញុំ", color="active"),
           KeyboardButton("🗑️ លុប Service Fox", color="danger"))
    kb.row(KeyboardButton("⚙️ Fox Setup", color="progress"),
           KeyboardButton("🏠 Admin Menu", color="inactive"))
    return kb

def _fox_admin_panel(uid):
    cfg = _fox_load_cfg()
    ready = bool(_fox_mod and _fox_mod.fox_ready(cfg))
    mk = float(cfg.get("markup_pct") or 15)
    bal_s = "—"
    if ready:
        try:
            bal_s = f"${_fox_mod.fox_balance(cfg):.2f}"
        except Exception as e:
            bal_s = f"err: {e}"
    n_fox = sum(1 for s in smm_services.values() if isinstance(s, dict) and (
        s.get("fox") or s.get("provider_id") == "fox" or s.get("fox_game_code")))
    bot.send_message(
        uid,
        f"🎮 <b>Game Topup (Fox)</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Status: <b>{'✅ Ready' if ready else '⚠️ មិនទាន់ Setup'}</b>\n"
        f"Markup: <b>{mk:g}%</b>\n"
        f"Balance: <b>{bal_s}</b>\n"
        f"Services: <b>{n_fox}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"UID/Key អាចដាក់ក្នុង Render env: FOX_UID, FOX_API_KEY, FOX_API_SECRET",
        parse_mode="HTML",
        reply_markup=admin_fox_kb(),
    )

def _fox_list_my_services(uid):
    rows = []
    for slug, s in list(smm_services.items()):
        if not isinstance(s, dict):
            continue
        if not (s.get("fox") or s.get("provider_id") == "fox" or s.get("fox_game_code")):
            continue
        rows.append((slug, s))
    if not rows:
        bot.send_message(uid, "📭 មិនទាន់មាន Service Fox — ចុច ➕ បន្ថែម Game Fox", reply_markup=admin_fox_kb())
        return
    lines = [f"📋 <b>Service Fox ({len(rows)})</b>\n"]
    for slug, s in rows[:40]:
        price = s.get("flat_price") or s.get("price") or "?"
        lines.append(f"• <code>{slug}</code>\n  {s.get('label', slug)} · ${price}")
    if len(rows) > 40:
        lines.append(f"… +{len(rows)-40} more")
    bot.send_message(uid, "\n".join(lines), parse_mode="HTML", reply_markup=admin_fox_kb())

def _fox_show_games(uid, page=0):
    cfg = _fox_load_cfg()
    if not (_fox_mod and _fox_mod.fox_ready(cfg)):
        bot.send_message(uid, "⚠️ Fox មិនទាន់ Ready — បំពេញ FOX_UID / FOX_API_KEY / FOX_API_SECRET", reply_markup=admin_fox_kb())
        return
    try:
        games = _fox_mod.fox_list_games(cfg) or []
    except Exception as e:
        bot.send_message(uid, f"❌ ទាញ games មិនបាន: {e}", reply_markup=admin_fox_kb())
        return
    if not games:
        bot.send_message(uid, "📭 API គ្មាន game", reply_markup=admin_fox_kb())
        return
    per = 8
    total_p = max(1, (len(games) + per - 1) // per)
    page = max(0, min(page, total_p - 1))
    chunk = games[page * per:(page + 1) * per]
    kb = InlineKeyboardMarkup()
    for g in chunk:
        code = str(g.get("code") or g.get("id") or "")
        name = str(g.get("name") or code)[:40]
        kb.add(InlineKeyboardButton(f"🎮 {name}", callback_data=f"foxgame:{code}", color="active"))
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"foxpage:{page-1}", color="progress"))
    nav.append(InlineKeyboardButton(f"{page+1}/{total_p}", callback_data="foxnoop", color="inactive"))
    if page < total_p - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"foxpage:{page+1}", color="progress"))
    if nav:
        kb.row(*nav)
    bot.send_message(uid, f"🎮 <b>ជ្រើស Game</b> ({len(games)} games)", parse_mode="HTML", reply_markup=kb)

def _fox_add_items_from_game(uid, game_code):
    cfg = _fox_load_cfg()
    if not (_fox_mod and _fox_mod.fox_ready(cfg)):
        bot.send_message(uid, "⚠️ Fox មិន Ready", reply_markup=admin_fox_kb())
        return
    try:
        detail = _fox_mod.fox_game_detail(cfg, game_code) or {}
    except Exception as e:
        bot.send_message(uid, f"❌ {e}", reply_markup=admin_fox_kb())
        return
    items = detail.get("items") or detail.get("packages") or detail.get("products") or []
    gname = detail.get("name") or game_code
    if not items:
        bot.send_message(uid, f"📭 {gname} គ្មាន item", reply_markup=admin_fox_kb())
        return
    mk = float(cfg.get("markup_pct") or 15) / 100.0
    added = 0
    for it in items:
        icode = str(it.get("code") or it.get("id") or it.get("item_code") or "")
        if not icode:
            continue
        iname = str(it.get("name") or icode)
        cost = float(it.get("reseller_price") or it.get("price") or it.get("cost") or it.get("amount") or 0)
        try:
            sell = float(_fox_mod.sell_price(cost, float(cfg.get("markup_pct") or 15)))
        except Exception:
            sell = round(cost * (1 + mk) + 1e-9, 4)
        try:
            sell = _ceil_price_2(sell)
        except Exception:
            pass
        slug = f"fox_{game_code}_{icode}".replace(" ", "_")[:64]
        smm_services[slug] = {
            "label": f"{gname} · {iname}",
            "category": f"Game · {gname}",
            "flat_price": sell,
            "price": sell,
            "fox_cost": float(cost),  # supplier cost — used when markup changes
            "cost_rate": 0,
            "fox": True,
            "provider_id": "fox",
            "fox_game_code": game_code,
            "fox_item_code": icode,
            "description": f"Game topup · {gname}",
            "min": 1,
            "max": 1,
        }
        added += 1
    _save(SMM_SVC_FILE, smm_services)
    bot.send_message(
        uid,
        f"✅ បន្ថែម <b>{added}</b> item ពី <b>{gname}</b>\nMarkup {float(cfg.get('markup_pct') or 15):g}%",
        parse_mode="HTML",
        reply_markup=admin_fox_kb(),
    )
'''

def main():
    src = BOT.read_text(encoding="utf-8")
    if MARKER in src:
        print("[inject_fox] already present")
        return

    # 1) Insert core block before admin_kb
    needle = "def admin_kb():"
    if needle not in src:
        raise SystemExit("admin_kb not found")
    src = src.replace(needle, INJECT + "\n\n" + needle, 1)

    # 2) Add Game Topup button to admin_kb
    old_row = '''    kb.row(KeyboardButton("📊 ការបញ្ជា SMM", color="active"),
           KeyboardButton("📦 មុខងារ SMM", color="progress"))'''
    new_row = '''    kb.row(KeyboardButton("📊 ការបញ្ជា SMM", color="active"),
           KeyboardButton("📦 មុខងារ SMM", color="progress"))
    kb.row(KeyboardButton("🎮 Game Topup", color="active"))'''
    if old_row in src and "Game Topup" not in src[src.find("def admin_kb()"):src.find("def admin_kb()") + 800]:
        src = src.replace(old_row, new_row, 1)
        print("[inject_fox] admin button added")
    else:
        print("[inject_fox] admin button skip/exists")

    # 3) Message handlers — append near other admin text handlers
    handler = r'''
# === FOX ADMIN HANDLERS ===
def _fox_btn(text, *needles):
    """Match ReplyKeyboard text even after premium-emoji strip (Telegram may drop leading emoji)."""
    t = (text or "").strip()
    # remove common variation selectors / spaces
    for n in needles:
        if t == n or t.endswith(n) or n in t:
            return True
        # also match without emoji prefix on needle
        bare = n
        for ch in ("🎮", "➕", "💰", "💹", "📋", "🗑️", "⚙️", "📦", "🏠"):
            bare = bare.replace(ch, "").strip()
        if bare and (t == bare or t.endswith(bare) or bare in t):
            return True
    return False

@bot.message_handler(func=lambda m: m.chat.id == ADMIN_ID and _fox_btn(
    m.text,
    "Game Topup", "បញ្ជី Game Fox", "បន្ថែម Game Fox",
    "Fox Balance", "Fox Markup", "Service Fox",
    "លុប Service Fox", "Fox Setup",
    "🎮 Game Topup", "🎮 បញ្ជី Game Fox", "➕ បន្ថែម Game Fox",
    "💰 Fox Balance", "💹 Fox Markup %", "📋 Service Fox របស់ខ្ញុំ",
    "🗑️ លុប Service Fox", "⚙️ Fox Setup",
))
def _fox_admin_text(message):
    uid = message.chat.id
    if uid != ADMIN_ID:
        return
    t = (message.text or "").strip()
    if _fox_btn(t, "Game Topup"):
        _fox_admin_panel(uid); return
    if _fox_btn(t, "បញ្ជី Game Fox", "បន្ថែម Game Fox"):
        _fox_show_games(uid, 0); return
    if _fox_btn(t, "Fox Balance"):
        cfg = _fox_load_cfg()
        if not (_fox_mod and _fox_mod.fox_ready(cfg)):
            bot.send_message(uid, "⚠️ Fox មិន Ready", reply_markup=admin_fox_kb()); return
        try:
            b = _fox_mod.fox_balance(cfg)
            bot.send_message(uid, f"💰 Fox Balance: <b>${b:.2f}</b>", parse_mode="HTML", reply_markup=admin_fox_kb())
        except Exception as e:
            bot.send_message(uid, f"❌ {e}", reply_markup=admin_fox_kb())
        return
    if _fox_btn(t, "Fox Markup"):
        waiting[uid] = {"step": "fox_markup"}
        bot.send_message(uid, "💹 ផ្ញើ Markup % (ឧ: <code>15</code>)", parse_mode="HTML", reply_markup=cancel_kb())
        return
    if _fox_btn(t, "Service Fox"):
        _fox_list_my_services(uid); return
    if _fox_btn(t, "លុប Service Fox"):
        waiting[uid] = {"step": "fox_del_slug"}
        bot.send_message(uid, "🗑️ ផ្ញើ slug Service Fox ដែលចង់លុប\nឧ: <code>fox_freefire_xxx</code>", parse_mode="HTML", reply_markup=cancel_kb())
        return
    if _fox_btn(t, "Fox Setup"):
        cfg = _fox_load_cfg()
        bot.send_message(
            uid,
            "⚙️ <b>Fox Setup</b>\n"
            f"UID: <code>{cfg.get('uid') or '—'}</code>\n"
            f"Key: <code>{(cfg.get('api_key') or '—')[:8]}…</code>\n"
            f"Secret: {'✅' if cfg.get('api_secret') else '—'}\n"
            "ដាក់តាម Render Environment:\n"
            "<code>FOX_UID</code> <code>FOX_API_KEY</code> <code>FOX_API_SECRET</code>",
            parse_mode="HTML",
            reply_markup=admin_fox_kb(),
        )

@bot.callback_query_handler(func=lambda c: (c.data or "").startswith(("foxgame:", "foxpage:", "foxnoop")))
def _fox_admin_cb(call):
    uid = call.message.chat.id
    if uid != ADMIN_ID:
        bot.answer_callback_query(call.id); return
    data = call.data or ""
    bot.answer_callback_query(call.id)
    if data == "foxnoop":
        return
    if data.startswith("foxpage:"):
        try:
            pg = int(data.split(":")[1])
        except Exception:
            pg = 0
        try:
            bot.delete_message(uid, call.message.message_id)
        except Exception:
            pass
        _fox_show_games(uid, pg)
        return
    if data.startswith("foxgame:"):
        code = data.split(":", 1)[1]
        _fox_add_items_from_game(uid, code)
        return

# waiting steps for fox markup / delete
_FOX_WAIT_HOOK = True

@bot.message_handler(func=lambda m: (
    m.chat.id == ADMIN_ID
    and isinstance(waiting.get(m.chat.id), dict)
    and waiting.get(m.chat.id, {}).get("step") in ("fox_markup", "fox_del_slug")
))
def _fox_admin_wait(message):
    uid = message.chat.id
    step = waiting.get(uid) or {}
    text = (message.text or "").strip()
    if text in ("/cancel", "✕ Cancel", "Cancel"):
        waiting.pop(uid, None)
        bot.send_message(uid, "❌ Cancelled", reply_markup=admin_fox_kb())
        return
    if step.get("step") == "fox_markup":
        try:
            v = float(text.replace("%", "").strip())
            if v < 0 or v > 500:
                raise ValueError("range")
            updated, samples = _fox_apply_markup_and_reprice(uid, v)
            waiting.pop(uid, None)
            bot.send_message(uid, f"✅ Fox Markup = <b>{v:g}%</b>\n🔄 បានអាប់ដេត <b>{updated}</b> service" + (("\n" + "\n".join(samples)) if samples else ""), parse_mode="HTML", reply_markup=admin_fox_kb())
        except Exception:
            bot.send_message(uid, "⚠️ ផ្ញើលេខ % ត្រឹមត្រូវ (ឧ: 15)", reply_markup=cancel_kb())
        return
    if step.get("step") == "fox_del_slug":
        slug = text
        s = smm_services.get(slug)
        if s and (s.get("fox") or s.get("fox_game_code") or s.get("provider_id") == "fox"):
            del smm_services[slug]
            _save(SMM_SVC_FILE, smm_services)
            waiting.pop(uid, None)
            bot.send_message(uid, f"✅ លុប <code>{slug}</code>", parse_mode="HTML", reply_markup=admin_fox_kb())
        else:
            waiting.pop(uid, None)
            bot.send_message(uid, "❌ រកមិនឃើញ Fox service នេះ", reply_markup=admin_fox_kb())
        return

'''
    # Insert handler before bot.infinity_polling or if __name__
    anchor = 'if __name__ == "__main__":'
    if anchor not in src:
        anchor = "bot.infinity_polling"
    if anchor in src:
        src = src.replace(anchor, handler + "\n\n" + anchor, 1)
        print("[inject_fox] handlers added")
    else:
        src += "\n" + handler
        print("[inject_fox] handlers appended")

    # 4) waiting step handling — hook into generic text when step fox_markup
    # Find a central waiting handler pattern
    step_hook = '''
    # fox admin steps
    if isinstance(step, dict) and step.get("step") == "fox_markup" and uid == ADMIN_ID:
        try:
            v = float((text or "").replace("%", "").strip())
            if v < 0 or v > 500:
                raise ValueError("range")
            cfg = _fox_load_cfg()
            cfg["markup_pct"] = v
            _fox_save_cfg(cfg)
            waiting.pop(uid, None)
            bot.send_message(uid, f"✅ Fox Markup = <b>{v:g}%</b>", parse_mode="HTML", reply_markup=admin_fox_kb())
        except Exception:
            bot.send_message(uid, "⚠️ ផ្ញើលេខ % ត្រឹមត្រូវ (ឧ: 15)", reply_markup=cancel_kb())
        return
    if isinstance(step, dict) and step.get("step") == "fox_del_slug" and uid == ADMIN_ID:
        slug = (text or "").strip()
        if slug in smm_services and (smm_services[slug].get("fox") or smm_services[slug].get("fox_game_code")):
            del smm_services[slug]
            _save(SMM_SVC_FILE, smm_services)
            waiting.pop(uid, None)
            bot.send_message(uid, f"✅ លុប <code>{slug}</code>", parse_mode="HTML", reply_markup=admin_fox_kb())
        else:
            bot.send_message(uid, "❌ រកមិនឃើញ Fox service នេះ", reply_markup=admin_fox_kb())
            waiting.pop(uid, None)
        return
'''
    # Insert after "step = waiting.get(uid" style blocks - find fox_player_id handler end or generic
    if 'step") == "fox_markup"' not in src:
        # Try insert near fox_player_id step if present after patch, else after a known waiting pattern
        fox_step_marker = 'step") == "fox_player_id"'
        if fox_step_marker in src:
            # insert before fox_player_id block
            idx = src.find(fox_step_marker)
            # find start of that if block
            start = src.rfind("\n    if isinstance(step", 0, idx)
            if start > 0:
                src = src[:start] + "\n" + step_hook + src[start:]
                print("[inject_fox] waiting steps near fox_player_id")
            else:
                src = src.replace(fox_step_marker, step_hook + "\n    if isinstance(step, dict) and step.get(" + fox_step_marker, 1)
                print("[inject_fox] waiting steps alt")
        else:
            # attach to message handler that uses waiting
            marker2 = "step = waiting.get(uid"
            if marker2 in src:
                # find next few lines after first step= and inject after get
                i = src.find(marker2)
                j = src.find("\n", i)
                # find a good return path - insert before first "if isinstance(step" after marker2
                k = src.find("if isinstance(step", j)
                if k > 0 and k - j < 500:
                    src = src[:k] + step_hook + "\n    " + src[k:]
                    print("[inject_fox] waiting steps at message handler")
                else:
                    print("[inject_fox] WARN: could not place waiting steps cleanly")
            else:
                print("[inject_fox] WARN: no waiting hook point")

    # Wire into admin hub BEFORE "unknown button" catch-all
    catch = '        bot.send_message(uid, "❓ ប្រើប៊ូតុង Menu ខាងក្រោម។", reply_markup=_kb_reply); return'
    fox_hub = (
        '        if (_hc in ("Game Topup",) or ("Game Topup" in (_hub or ""))):\n'
        '            try:\n'
        '                _fox_admin_panel(uid)\n'
        '            except Exception as _fe:\n'
        '                bot.send_message(uid, f"❌ Fox panel: {_fe}", reply_markup=admin_kb())\n'
        '            return\n\n'
        + catch
    )
    if catch in src and 'Game Topup" in (_hub' not in src:
        src = src.replace(catch, fox_hub, 1)
        print("[inject_fox] hub Game Topup wired")
    else:
        print("[inject_fox] hub wire skip")

    # Hub: all fox submenu buttons
    catch = '        bot.send_message(uid, "❓ ប្រើប៊ូតុង Menu ខាងក្រោម។", reply_markup=_kb_reply); return'
    hub_path = Path(__file__).with_name("fox_hub_fragment.txt")
    if catch in src and "_is_fox_hub" not in src and hub_path.exists():
        src = src.replace(catch, hub_path.read_text(encoding="utf-8") + "\n" + catch, 1)
        print("[inject_fox] hub ALL fox buttons wired")
    _as = "        _is_master_admin = (uid == ADMIN_ID)  # gate for master-only features"
    steps_path = Path(__file__).with_name("fox_steps_fragment.txt")
    if _as in src and "Fox markup / delete slug" not in src and steps_path.exists():
        src = src.replace(_as, _as + "\n" + steps_path.read_text(encoding="utf-8"), 1)
        print("[inject_fox] waiting steps in admin section")

    BOT.write_text(src, encoding="utf-8")
    print("[inject_fox] applied full master inject")

if __name__ == "__main__":
    main()
