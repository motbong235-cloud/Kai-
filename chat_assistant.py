# -*- coding: utf-8 -*-
"""
chat_assistant.py — ជំនួយការឆាតអតិថិជន សម្រាប់ Kai JakLike (Telegram Business / Chatbots)

ដំណើរការពេល bot នេះត្រូវបានភ្ជាប់ក្នុង Telegram > Settings > Telegram Business > Chatbots
(ត្រូវការ Telegram Premium លើអាខោនម្ចាស់ + បើក Business Mode ក្នុង @BotFather)។
- ឆ្លើយសារអតិថិជនក្នុងឆាតអាខោនម្ចាស់ ជំនួសម្ចាស់ (business_message)។
- មិនប៉ះពាល់ឆាត /start ធម្មតារបស់ shop bot ទេ។
- ENV: CHAT_ASSISTANT=0 (បិទ) · GROQ_API_KEY / GEMINI_API_KEY (AI ស្រេចចិត្ត) · CA_OWNER_QUIET_MIN (30)
- ពាក្យបញ្ជា admin: /ca_status /ca_pause /ca_resume /ca_faq /ca_addfaq /ca_delfaq /ca_reload
"""
import os, re, json, time, threading, logging

log = logging.getLogger("chat_assistant")
_lock = threading.RLock()

OWNER_QUIET_SEC = int(os.getenv("CA_OWNER_QUIET_MIN", "30") or 30) * 60
HANDOFF_SEC = 6 * 3600
GREET_EVERY_SEC = 12 * 3600
MAX_REPLIES_PER_MIN = 6
NOTIFY_EVERY_SEC = 600

DEFAULT_FAQ = [
    {"keywords": ["សួស្តី", "សួរស្តី", "hello", "hi ", "hey", "ជម្រាបសួរ"],
     "reply": "សួស្តី! 👋 ស្វាគមន៍មកកាន់ Kai JakLike។ សូមសួរអំពី តម្លៃ / របៀបបញ្ជាទិញ / របៀបបញ្ចូលលុយ ឬវាយ “admin” ដើម្បីជួបអ្នកគ្រប់គ្រង។"},
    {"keywords": ["តម្លៃ", "price", "ប៉ុន្មាន", "how much", "ថ្លៃ"],
     "reply": "តម្លៃសេវាទាំងអស់មើលបានក្នុង @KaiJakLikeBot (ចុច Services)។ តម្លៃអាចផ្លាស់ប្តូរតាមពេលវេលា។ ប្រាប់ខ្ញុំថាអ្នកចង់បានសេវាអ្វី។"},
    {"keywords": ["បញ្ជាទិញ", "order", "របៀបទិញ", "ទិញយ៉ាងម៉េច", "how to order"],
     "reply": "របៀបបញ្ជាទិញ៖\n1) បើក @KaiJakLikeBot\n2) បញ្ចូលលុយចូល Wallet តាម KHQR\n3) ជ្រើសសេវា → ដាក់ Link → បញ្ជាក់\nប្រព័ន្ធដំណើរការអូតូមាទិកបន្ទាប់ពីទូទាត់។"},
    {"keywords": ["បញ្ចូលលុយ", "deposit", "top up", "topup", "khqr", "ទូទាត់", "បង់លុយ", "wallet"],
     "reply": "បញ្ចូលលុយ៖ ក្នុង @KaiJakLikeBot ចុច Wallet/Deposit → ជ្រើសចំនួន → ស្កេន KHQR ដោយ ABA ឬធនាគារក្នុង Bakong។ បើបង់ហើយមិនទាន់ចូល សូមផ្ញើរូបថតវិក្កយបត្រ ឬវាយ “admin”។"},
    {"keywords": ["យូរទេ", "ចូលពេលណា", "រយៈពេល", "how long", "delivery", "មិនទាន់ចូល"],
     "reply": "ភាគច្រើនចូលក្នុងរយៈពេលខ្លី ប៉ុន្តែអាចយូរជាងនេះតាមសេវា។ បើយូរពេក សូមផ្ញើលេខ Order ID មក ឬវាយ “admin”។"},
    {"keywords": ["refund", "សងលុយ", "ត្រឡប់លុយ", "ប្រាក់វិញ", "បាត់លុយ"],
     "reply": "បើមានបញ្ហាលើការបញ្ជាទិញ សូមផ្ញើលេខ Order ID និងរូបថតមក។ អ្នកគ្រប់គ្រងនឹងពិនិត្យ ហើយប្រាប់លទ្ធផល។"},
    {"keywords": ["អរគុណ", "thanks", "thank you", "អរគុន"],
     "reply": "អរគុណច្រើន! 🙏 បើមានអ្វីត្រូវការបន្ថែម សូមសួរបានគ្រប់ពេល។"},
]
DEFAULT_INFO = """ឈ្មោះហាង: Kai JakLike (Telegram SMM shop, កម្ពុជា)
Bot ហាង: @KaiJakLikeBot
សេវា: SMM (Like/Follow/View...) — មើលតម្លៃក្នុង bot
ការទូទាត់: បញ្ចូលលុយចូល Wallet តាម KHQR (ABA/Bakong)
ច្បាប់: មិនសន្យាសងលុយ ឬបញ្ចុះតម្លៃដោយខ្លួនឯង។ បើមិនដឹង ឲ្យអតិថិជនវាយ “admin”។
"""
HUMAN_RE = re.compile(r"(admin|អែតមីន|អ្នកគ្រប់គ្រង|ជួបមនុស្ស|\bhuman\b|ទាក់ទង\s*admin)", re.I)


def _atomic_write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text); f.flush()
        try: os.fsync(f.fileno())
        except OSError: pass
    os.replace(tmp, path)

def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except Exception as e:
        try: os.replace(path, "%s.corrupt-%d" % (path, int(time.time())))
        except OSError: pass
        log.error("%s ខូច (%s) — ចម្លងទុក", path, e)
        return default


class ChatAssistant:
    def __init__(self, bot, data_dir, is_admin, admin_id=0):
        self.bot, self.is_admin, self.admin_id = bot, is_admin, int(admin_id or 0)
        self.state_file = os.path.join(data_dir, "chat_assistant_state.json")
        self.faq_file = os.path.join(data_dir, "chat_assistant_faq.json")
        self.info_file = os.path.join(data_dir, "chat_assistant_info.txt")
        self.groq = os.getenv("GROQ_API_KEY", "").strip()
        self.gemini = os.getenv("GEMINI_API_KEY", "").strip()
        self.state = {"connections": {}, "chats": {}, "paused": False, "stats": {"replied": 0, "ai": 0, "handoff": 0}}
        self.faq, self.info, self._last_save = [], DEFAULT_INFO, 0.0
        self.load()

    # ---- storage
    def load(self):
        st = _load_json(self.state_file, None)
        if isinstance(st, dict): self.state.update(st)
        faq = _load_json(self.faq_file, None)
        if not isinstance(faq, list) or not faq:
            faq = DEFAULT_FAQ
            _atomic_write(self.faq_file, json.dumps(faq, ensure_ascii=False, indent=2))
        self.faq = faq
        if os.path.exists(self.info_file):
            with open(self.info_file, "r", encoding="utf-8") as f: self.info = f.read()[:4000]
        else:
            _atomic_write(self.info_file, DEFAULT_INFO)

    def save(self, force=False):
        now = time.time()
        if not force and now - self._last_save < 5: return
        with _lock:
            cut = now - 14 * 86400
            for k in [k for k, v in self.state["chats"].items() if v.get("seen", 0) < cut]:
                del self.state["chats"][k]
            _atomic_write(self.state_file, json.dumps(self.state, ensure_ascii=False))
            self._last_save = now

    def _chat(self, key):
        with _lock:
            c = self.state["chats"].setdefault(key, {}); c["seen"] = time.time(); return c

    # ---- sending
    def send(self, chat_id, text, conn_id=None):
        kw = {"business_connection_id": conn_id} if conn_id else {}
        try:
            return self.bot.send_message(chat_id, text[:4000], **kw)
        except Exception as e:
            log.warning("send failed: %s", e)

    def typing(self, chat_id, conn_id):
        try:
            self.bot.send_chat_action(chat_id, "typing", business_connection_id=conn_id)
        except Exception:
            pass

    # ---- logic
    def faq_match(self, text):
        t = " " + re.sub(r"\s+", " ", (text or "").lower()).strip() + " "
        best, bh = None, 0
        for r in self.faq:
            h = sum(1 for k in r.get("keywords", []) if k and k.lower() in t)
            if h > bh: best, bh = r, h
        return best["reply"] if best else None

    def ai_reply(self, text):
        import requests
        prompt = ("អ្នកគឺជាជំនួយការឆាតរបស់ហាង។ ឆ្លើយជាភាសាខ្មែរ ខ្លី ច្បាស់ សុភាព (ក្រោម 5 ប្រយោគ)។ ប្រើតែព័ត៌មានខាងក្រោម។ "
                  "បើមិនដឹង ឬជាបញ្ហាលុយ/ការសង/ការបញ្ចុះតម្លៃ កុំស្មាន ឬសន្យា ប្រាប់អតិថិជនឲ្យវាយ “admin”។\n\n=== ព័ត៌មានហាង ===\n" + self.info)
        try:
            if self.groq:
                r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                                  headers={"Authorization": "Bearer " + self.groq},
                                  json={"model": "llama-3.3-70b-versatile", "temperature": 0.3, "max_tokens": 350,
                                        "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": text[:800]}]},
                                  timeout=25)
                return r.json()["choices"][0]["message"]["content"].strip() or None
            if self.gemini:
                r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                                  params={"key": self.gemini},
                                  json={"systemInstruction": {"parts": [{"text": prompt}]},
                                        "contents": [{"role": "user", "parts": [{"text": text[:800]}]}],
                                        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 350}}, timeout=25)
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip() or None
        except Exception as e:
            log.warning("AI error: %s", e)
        return None

    def notify_admin(self, user, text, reason, key, force=False):
        if not self.admin_id: return
        c = self._chat(key); now = time.time()
        if not force and now - c.get("notified", 0) < NOTIFY_EVERY_SEC: return
        c["notified"] = now
        uname = ("@" + user.username) if getattr(user, "username", None) else "(គ្មាន username)"
        name = ((getattr(user, "first_name", "") or "") + " " + (getattr(user, "last_name", "") or "")).strip() or "?"
        try:
            self.bot.send_message(self.admin_id, "🔔 %s\nអតិថិជន: %s %s\nID: %s\nសារ: %s\ntg://user?id=%s" % (
                reason, name, uname, user.id, (text or "[មិនមែនអក្សរ]")[:500], user.id))
        except Exception as e:
            log.warning("notify admin failed: %s", e)

    def _done(self, c, now):
        c["replies"] = [t for t in c.get("replies", []) if now - t < 60] + [now]
        self.state["stats"]["replied"] += 1
        self.save()

    def handle_customer(self, chat_id, user, text, conn_id):
        key = "%s:%s" % (conn_id, chat_id); now = time.time(); c = self._chat(key)
        if self.state.get("paused"): return
        if now < c.get("owner_last", 0) + OWNER_QUIET_SEC: return
        if now < c.get("handoff_until", 0): return
        if len([t for t in c.get("replies", []) if now - t < 60]) >= MAX_REPLIES_PER_MIN: return
        first = now - c.get("greeted", 0) > GREET_EVERY_SEC
        if not text:
            self.send(chat_id, "ទទួលបានហើយ 🙏 សូមរង់ចាំបន្តិច អ្នកគ្រប់គ្រងនឹងមើល។", conn_id)
            self.notify_admin(user, None, "សារមិនមែនអក្សរ (រូប/ឯកសារ)", key)
            return self._done(c, now)
        self.typing(chat_id, conn_id)
        if HUMAN_RE.search(text):
            c["handoff_until"] = now + HANDOFF_SEC; self.state["stats"]["handoff"] += 1
            self.send(chat_id, "បានហើយ ✅ ខ្ញុំបានប្រាប់អ្នកគ្រប់គ្រងហើយ។ សូមរង់ចាំការឆ្លើយតបក្នុងពេលឆាប់ៗ។", conn_id)
            self.notify_admin(user, text, "ស្នើជួប admin", key, force=True)
            return self._done(c, now)
        reply = self.faq_match(text); used_ai = False
        if not reply and (self.groq or self.gemini):
            reply = self.ai_reply(text); used_ai = bool(reply)
        if not reply:
            reply = "សូមអភ័យទោស ខ្ញុំមិនទាន់យល់សំណួរនេះទេ។ សូមសួរអំពី តម្លៃ / របៀបបញ្ជាទិញ / របៀបបញ្ចូលលុយ ឬវាយ “admin” ដើម្បីជួបអ្នកគ្រប់គ្រង។"
            self.notify_admin(user, text, "bot មិនអាចឆ្លើយ", key)
        if first and not reply.startswith("សួស្តី"): reply = "សួស្តី! 👋\n" + reply
        c["greeted"] = now
        self.send(chat_id, reply, conn_id)
        if used_ai: self.state["stats"]["ai"] += 1
        self._done(c, now)

    # ---- business events
    def on_connection(self, bc):
        rights = getattr(bc, "rights", None)
        can_reply = getattr(rights, "can_reply", None) if rights is not None else getattr(bc, "can_reply", True)
        owner = getattr(bc, "user", None)
        self.state["connections"][bc.id] = {"owner_id": getattr(owner, "id", None),
                                            "can_reply": True if can_reply is None else bool(can_reply),
                                            "enabled": bool(getattr(bc, "is_enabled", True))}
        self.save(True)
        if self.admin_id:
            try:
                self.bot.send_message(self.admin_id, "🔗 Chat Assistant: %s%s" % (
                    "បានតភ្ជាប់" if getattr(bc, "is_enabled", True) else "ត្រូវបានបិទ",
                    "" if self.state["connections"][bc.id]["can_reply"] else " (⚠️ គ្មានសិទ្ធិឆ្លើយសារ — បើកក្នុង Business settings)"))
            except Exception: pass

    def on_message(self, m):
        conn_id = getattr(m, "business_connection_id", None)
        frm = m.from_user
        if not conn_id or frm is None or getattr(frm, "is_bot", False): return
        conn = self.state["connections"].get(conn_id)
        if conn is None:
            try:
                info = self.bot.get_business_connection(conn_id)
                conn = {"owner_id": getattr(info.user, "id", None), "can_reply": True, "enabled": bool(info.is_enabled)}
                self.state["connections"][conn_id] = conn
            except Exception:
                conn = {}
        key = "%s:%s" % (conn_id, m.chat.id)
        if conn.get("owner_id") and frm.id == conn["owner_id"]:
            self._chat(key)["owner_last"] = time.time(); return    # ម្ចាស់ឆ្លើយខ្លួនឯង → bot ស្ងាត់
        if conn.get("enabled") is False or conn.get("can_reply") is False: return
        text = getattr(m, "text", None) or getattr(m, "caption", None)
        self.handle_customer(m.chat.id, frm, text, conn_id)

    # ---- admin commands
    def command(self, text):
        parts = text.strip().split(None, 1)
        cmd = parts[0].split("@")[0].lower(); arg = parts[1].strip() if len(parts) > 1 else ""
        s = self.state["stats"]
        if cmd == "/ca_status":
            conns = ", ".join("%s%s" % (k[:6], "" if v.get("can_reply", True) else "(គ្មានសិទ្ធិឆ្លើយ)") for k, v in self.state["connections"].items()) or "មិនទាន់មាន"
            return "Chat Assistant: %s\nConnections: %s\nឆ្លើយ %d (AI %d) · handoff %d\nAI: %s · FAQ: %d" % (
                "⏸ ផ្អាក" if self.state["paused"] else "▶️ ដំណើរការ", conns, s["replied"], s["ai"], s["handoff"],
                "Groq" if self.groq else ("Gemini" if self.gemini else "បិទ"), len(self.faq))
        if cmd == "/ca_pause": self.state["paused"] = True; self.save(True); return "⏸ បានផ្អាក Chat Assistant"
        if cmd == "/ca_resume": self.state["paused"] = False; self.save(True); return "▶️ បានបន្ត Chat Assistant"
        if cmd == "/ca_faq":
            return "\n".join("%d. %s → %s" % (i + 1, ", ".join(r["keywords"][:4]), r["reply"][:50].replace("\n", " ")) for i, r in enumerate(self.faq))[:3900] or "គ្មាន"
        if cmd == "/ca_addfaq":
            if "|" not in arg: return "ទម្រង់: /ca_addfaq ពាក្យ1, ពាក្យ2 | ចម្លើយ"
            k, r = arg.split("|", 1); kw = [x.strip() for x in k.split(",") if x.strip()]
            if not kw or not r.strip(): return "ទម្រង់: /ca_addfaq ពាក្យ1, ពាក្យ2 | ចម្លើយ"
            self.faq.append({"keywords": kw, "reply": r.strip()[:1500]})
            _atomic_write(self.faq_file, json.dumps(self.faq, ensure_ascii=False, indent=2)); return "✅ បានបន្ថែម (សរុប %d)" % len(self.faq)
        if cmd == "/ca_delfaq":
            try: r = self.faq.pop(int(arg) - 1)
            except Exception: return "ទម្រង់: /ca_delfaq លេខ (មើល /ca_faq)"
            _atomic_write(self.faq_file, json.dumps(self.faq, ensure_ascii=False, indent=2)); return "🗑 បានលុប: " + ", ".join(r["keywords"][:3])
        if cmd == "/ca_reload": self.load(); return "🔄 បានអានឡើងវិញ (FAQ %d)" % len(self.faq)
        return None


def install(bot, data_dir, is_admin, admin_id=0):
    """ហៅម្តងក្រោយបង្កើត `bot` — ត្រូវហៅមុន handler ទូទៅ ដើម្បីឲ្យពាក្យបញ្ជា /ca_* ចាប់បាន។"""
    if os.getenv("CHAT_ASSISTANT", "1").strip() == "0":
        return None
    ca = ChatAssistant(bot, data_dir, is_admin, admin_id)

    def _guard(fn):
        def w(*a):
            try: fn(*a)
            except Exception: log.exception("chat_assistant error")
        return w

    if hasattr(bot, "business_connection_handler"):
        bot.business_connection_handler(func=lambda bc: True)(_guard(ca.on_connection))
        bot.business_message_handler(func=lambda m: True)(_guard(ca.on_message))
    else:
        log.warning("pyTelegramBotAPI ចាស់ពេក (ត្រូវ >= 4.22) — Chat Assistant មិនដំណើរការ")

    @bot.message_handler(commands=["ca_status", "ca_pause", "ca_resume", "ca_faq", "ca_addfaq", "ca_delfaq", "ca_reload"])
    @_guard
    def _cmd(m):
        if not is_admin(m.from_user.id): return
        out = ca.command(m.text or "")
        if out: bot.reply_to(m, out)
    log.info("Chat Assistant ដំណើរការ (FAQ %d)", len(ca.faq))
    return ca
