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
_INSTANCE = None
_lock = threading.RLock()

OWNER_QUIET_SEC = int(os.getenv("CA_OWNER_QUIET_MIN", "30") or 30) * 60
HANDOFF_SEC = 0                 # 0 = មិនស្ងាត់ក្រោយបញ្ជូន admin — bot ឆ្លើយបន្តរហូត
GREET_EVERY_SEC = 12 * 3600
MAX_REPLIES_PER_MIN = 6
NOTIFY_EVERY_SEC = 600

DEFAULT_FAQ = [
    {"keywords": ["សួស្តី", "សួរស្តី", "hello", "hi ", "hey", "ជម្រាបសួរ"],
     "reply": "សួស្តី! 👋 ស្វាគមន៍មកកាន់ Kai JakLike។ សូមសួរអំពីសេវា ឬវាយ “admin” ដើម្បីជួបអ្នកគ្រប់គ្រង។"},
    {"keywords": ["សេវា", "service", "like", "follow", "view"],
     "reply": "សេវាទាំងអស់ និងព័ត៌មានលម្អិតមើលបានក្នុង @KaiJakLikeBot។ ប្រាប់ខ្ញុំថាអ្នកចង់បានសេវាអ្វី។"},
    {"keywords": ["អរគុណ", "thanks", "thank you", "អរគុន"],
     "reply": "អរគុណច្រើន! 🙏 បើមានអ្វីត្រូវការបន្ថែម សូមសួរបានគ្រប់ពេល។"},
]
# FAQ លំនាំដើមជំនាន់ដំបូង (មាន លុយ/order) — ជំនួសដោយស្វ័យប្រវត្តិ លុះត្រាតែ admin មិនបានកែ
_OLD_DEFAULT_KEY = {"សួស្តី", "តម្លៃ", "បញ្ជាទិញ", "បញ្ចូលលុយ", "យូរទេ", "refund", "អរគុណ"}
# សំណួរអំពីលុយ/Order របស់អតិថិជន → bot មិនឆ្លើយខ្លួនឯង បញ្ជូនទៅ admin ភ្លាម
MONEY_RE = re.compile(r"(លុយ|ប្រាក់|សមតុល្យ|balance|wallet|កាបូប|deposit|top\s*-?up|khqr|ទូទាត់|បង់|refund|"
                      r"order|អ័រឌ័រ|ការបញ្ជា|បញ្ជាទិញ|invoice|វិក្កយបត្រ|មិនទាន់ចូល|ចូលពេលណា|យូរ)", re.I)
DEFAULT_INFO = """ឈ្មោះហាង: Kai JakLike (Telegram SMM shop, កម្ពុជា)
Bot ហាង: @KaiJakLikeBot
សេវា: SMM (Like/Follow/View...) — មើលក្នុង bot
ច្បាប់: មិនប៉ះពាល់លុយ/Order/តម្លៃ។ សំណួរអំពីលុយ ឬ Order ឲ្យអតិថិជនវាយ “admin”។ បើមិនដឹង ក៏ឲ្យវាយ “admin”។
"""
TXT_FALLBACK = "សូមអភ័យទោស ខ្ញុំមិនទាន់យល់សំណួរនេះទេ។ សូមសួរអំពីសេវា ឬវាយ “admin” ដើម្បីជួបអ្នកគ្រប់គ្រង។"
TXT_HANDOFF = "បានហើយ ✅ ខ្ញុំបានប្រាប់អ្នកគ្រប់គ្រងហើយ។ សូមរង់ចាំការឆ្លើយតបក្នុងពេលឆាប់ៗ។"
TXT_MONEY = "សំណួរអំពីលុយ ឬ Order ខ្ញុំមិនអាចឆ្លើយបានទេ ✅ ខ្ញុំបានបញ្ជូនទៅអ្នកគ្រប់គ្រងហើយ។ សូមផ្ញើលេខ Order ID ឬរូបថតមកផង ហើយរង់ចាំការឆ្លើយតប។"
PRICE_RE = re.compile(r"(តម្លៃ|ថ្លៃ|price|ប៉ុន្មាន|how much|cost|rate)", re.I)
BUY_RE = re.compile(r"(tiktok\s*khmer|tik\s*tok\s*khmer|ទីកតុក\s*ខ្មែរ|tiktok\s*promote|promote)|((ចង់\s*)?(ទិញ|buy)[^\n]{0,30}(tiktok|tik tok|ទីកតុក))|((tiktok|tik tok|ទីកតុក)[^\n]{0,30}(ទិញ|buy|order))", re.I)
CANCEL_RE = re.compile(r"^\s*(cancel|no|ទេ|បោះបង់|មិនយក|ឈប់)\s*$", re.I)
BUY_TTL = 20 * 60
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
    def __init__(self, bot, data_dir, is_admin, admin_id=0, is_user=None, price_lookup=None, buy=None):
        self.bot, self.is_admin, self.admin_id = bot, is_admin, int(admin_id or 0)
        self.is_user = is_user or (lambda uid: True)
        self.wait = {}
        self.last_ai_error = ""
        self.price_lookup = price_lookup
        self.buy = buy or {}
        self.state_file = os.path.join(data_dir, "chat_assistant_state.json")
        self.faq_file = os.path.join(data_dir, "chat_assistant_faq.json")
        self.info_file = os.path.join(data_dir, "chat_assistant_info.txt")
        self.state = {"connections": {}, "chats": {}, "paused": False, "stats": {"replied": 0, "ai": 0, "handoff": 0, "ignored": 0},
                      "cfg": {"only_users": True, "fallback": "", "handoff": "", "money": "",
                              "groq_key": "", "gemini_key": "", "openai_key": "", "openai_base": "https://api.openai.com/v1", "openai_model": "gpt-4o-mini"}}
        self.faq, self.info, self._last_save = [], DEFAULT_INFO, 0.0
        self.load()
        self._refresh_ai_keys()


    def apply_ai_cfg(self, cfg):
        """Sync keys from main bot Admin → AI Chat API (smm_ai.json)."""
        if not isinstance(cfg, dict):
            return
        c = self.state.setdefault("cfg", {})
        key = str(cfg.get("api_key") or "").strip()
        base = str(cfg.get("base_url") or "").strip().rstrip("/")
        model = str(cfg.get("model") or "").strip()
        if key and not key.startswith("•"):
            # Prefer mapping by base URL
            if "groq.com" in (base or "").lower():
                c["groq_key"] = key
                if model:
                    c["groq_model"] = model
            else:
                c["openai_key"] = key
                if base:
                    c["openai_base"] = base
                if model:
                    c["openai_model"] = model
            if cfg.get("system_prompt"):
                c["system_prompt"] = str(cfg.get("system_prompt"))[:4000]
        # enabled=false → clear keys so assistant does not call AI
        # (មិនយកប៊ូតុង បើក/បិទ AI របស់ admin ចម្បងមកបិទ assistant ទេ — ប្រើប៊ូតុង "🤖 AI" ក្នុង /ca ជំនួស)
        self._refresh_ai_keys()
        self.save(True)

    def _refresh_ai_keys(self):
        """Admin cfg keys first, then env. ចាត់ប្រភេទ key តាម prefix ទោះដាក់ខុសប្រអប់ (AIza…=Gemini, gsk_…=Groq)។"""
        c = self.state.get("cfg") or {}
        cands = [c.get("gemini_key"), c.get("groq_key"), c.get("openai_key"),
                 os.getenv("GEMINI_API_KEY", ""), os.getenv("GROQ_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")]
        gem = groq = oai = ""
        for k in cands:
            k = (k or "").strip()
            if not k or k.startswith("•"): continue
            if k.startswith("AIza") or k.startswith("AQ."): gem = gem or k      # Google (ទាំង key ទម្រង់ថ្មី AQ.…)
            elif k.startswith("gsk_"): groq = groq or k
            elif k.startswith("sk-"): oai = oai or k
            elif (c.get("openai_base") or "").strip().rstrip("/") not in ("", "https://api.openai.com/v1"): oai = oai or k   # OpenRouter/xAI…
            else: gem = gem or k                                                # មិនស្គាល់ + មិនមែន base ផ្ទាល់ខ្លួន → សន្មត Gemini
        self.gemini, self.groq, self.openai_key = gem, groq, oai
        self.openai_base = (c.get("openai_base") or "https://api.openai.com/v1").strip().rstrip("/")
        self.openai_model = (c.get("openai_model") or "gpt-4o-mini").strip()

    # ---- storage
    def load(self):
        st = _load_json(self.state_file, None)
        if isinstance(st, dict):
            cfg = dict(self.state["cfg"]); cfg.update(st.get("cfg") or {}); stats = dict(self.state["stats"]); stats.update(st.get("stats") or {})
            self.state.update(st); self.state["cfg"], self.state["stats"] = cfg, stats
        faq = _load_json(self.faq_file, None)
        if isinstance(faq, list) and {(r.get("keywords") or [""])[0] for r in faq} == _OLD_DEFAULT_KEY:
            faq = None                                   # ជំនាន់ដំបូងមិនបានកែ → ជំនួសដោយ default ថ្មី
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
        custom = (self.state.get("cfg") or {}).get("system_prompt") or ""
        if custom.strip():
            prompt = (custom.strip() + "\n\nច្បាប់ជាប់ជានិច្ច: ឆ្លើយជាខ្មែរខ្លីៗ។ មិនត្រូវនិយាយអំពីលុយ សមតុល្យ ឬ Order ឡើយ ហើយកុំសន្យាអ្វី។ បើមិនដឹង ប្រាប់ឲ្យវាយ “admin”។"
                      + "\n\n=== ព័ត៌មានហាង ===\n" + self.info)
        else:
            prompt = ("អ្នកគឺជាជំនួយការឆាតរបស់ហាង។ ឆ្លើយជាភាសាខ្មែរ ខ្លី ច្បាស់ សុភាព (ក្រោម 5 ប្រយោគ)។ ប្រើតែព័ត៌មានខាងក្រោម។ "
                      "មិនត្រូវនិយាយអំពីលុយ តម្លៃ សមតុល្យ ឬ Order ឡើយ។ បើមិនដឹង កុំស្មាន ប្រាប់អតិថិជនឲ្យវាយ “admin”។\n\n=== ព័ត៌មានហាង ===\n" + self.info)
        msgs = [{"role": "system", "content": prompt}, {"role": "user", "content": text[:800]}]
        cfg = self.state.get("cfg") or {}
        providers = []
        if self.gemini: providers.append("gemini")          # key ដែល admin ដាក់ចុងក្រោយ/ច្បាស់ជាង ឲ្យសាកមុន
        if self.groq: providers.append("groq")
        if getattr(self, "openai_key", None): providers.append("openai")
        self.last_ai_error = ""
        for prov in providers:
            try:
                if prov == "gemini":
                    for model in ("gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"):
                        gc = {"temperature": 0.3, "maxOutputTokens": 1024}
                        if "2.5" in model: gc["thinkingConfig"] = {"thinkingBudget": 0}
                        r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model,
                                          headers={"x-goog-api-key": self.gemini},
                                          json={"systemInstruction": {"parts": [{"text": prompt}]},
                                                "contents": [{"role": "user", "parts": [{"text": text[:800]}]}],
                                                "generationConfig": gc}, timeout=25)
                        j = r.json()
                        try:
                            out = j["candidates"][0]["content"]["parts"][0]["text"].strip()
                            if out: return out
                        except Exception:
                            pass
                        err = "Gemini(%s): %s" % (model, str((j.get("error") or {}).get("message") or j)[:160]); self.last_ai_error += err + "\n"; log.warning(err)
                elif prov == "groq":
                    models = [m for m in dict.fromkeys([cfg.get("groq_model"), "llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-20b", "gemma2-9b-it"]) if m]
                    for gm in models:
                        r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                                          headers={"Authorization": "Bearer " + self.groq},
                                          json={"model": gm, "temperature": 0.3, "max_tokens": 350, "messages": msgs}, timeout=25)
                        j = r.json()
                        if "choices" in j and j["choices"][0]["message"]["content"].strip():
                            if gm != cfg.get("groq_model"): cfg["groq_model"] = gm      # ចាំ model ដែលប្រើបាន
                            return j["choices"][0]["message"]["content"].strip()
                        em = str((j.get("error") or {}).get("message") or j)[:160]
                        err = "Groq(%s): %s" % (gm, em); self.last_ai_error += err + "\n"; log.warning(err)
                        if "model" not in em.lower(): break                            # កំហុសផ្សេង (key/quota) → កុំសាក model ផ្សេង
                else:
                    base = getattr(self, "openai_base", None) or "https://api.openai.com/v1"
                    r = requests.post(base.rstrip("/") + "/chat/completions",
                                      headers={"Authorization": "Bearer " + self.openai_key},
                                      json={"model": getattr(self, "openai_model", None) or "gpt-4o-mini", "temperature": 0.3, "max_tokens": 350, "messages": msgs}, timeout=25)
                    j = r.json()
                    if "choices" in j and j["choices"][0]["message"]["content"].strip():
                        return j["choices"][0]["message"]["content"].strip()
                    err = "OpenAI: %s" % str((j.get("error") or {}).get("message") or j)[:160]; self.last_ai_error += err + "\n"; log.warning(err)
            except Exception as e:
                err = "%s: %s" % (prov, str(e)[:160]); self.last_ai_error += err + "\n"; log.warning("AI error: %s", err)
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
                reason, name, uname, user.id, (text or "[មិនមែនអក្សរ]")[:1000], user.id))
        except Exception as e:
            log.warning("notify admin failed: %s", e)

    def _done(self, c, now):
        c["replies"] = [t for t in c.get("replies", []) if now - t < 60] + [now]
        self.state["stats"]["replied"] += 1
        self.save()

    def handle_customer(self, chat_id, user, text, conn_id):
        key = "%s:%s" % (conn_id, chat_id); now = time.time(); c = self._chat(key)
        if self.state.get("paused"): return
        if self.state["cfg"].get("only_users", True) and not self.is_user(user.id):
            self.state["stats"]["ignored"] = self.state["stats"].get("ignored", 0) + 1
            return                                       # មិនទាន់ធ្លាប់ប្រើ bot → មិនឆ្លើយ
        if now < c.get("owner_last", 0) + OWNER_QUIET_SEC: return
        if now < c.get("handoff_until", 0): return
        if len([t for t in c.get("replies", []) if now - t < 60]) >= MAX_REPLIES_PER_MIN: return
        first = now - c.get("greeted", 0) > GREET_EVERY_SEC
        if not text:
            self.send(chat_id, "ទទួលបានហើយ 🙏 សូមរង់ចាំបន្តិច អ្នកគ្រប់គ្រងនឹងមើល។", conn_id)
            self.notify_admin(user, None, "សារមិនមែនអក្សរ (រូប/ឯកសារ)", key)
            return self._done(c, now)
        self.typing(chat_id, conn_id)
        if self.buy_enabled():
            try:
                if self.buy_choose(chat_id, user, text, c, conn_id, key):
                    c["greeted"] = now; return self._done(c, now)
                if BUY_RE.search(text) and not HUMAN_RE.search(text) and self.buy_begin(chat_id, c, conn_id):
                    c["greeted"] = now; return self._done(c, now)
            except Exception:
                log.exception("buy flow")
        money = bool(MONEY_RE.search(text))
        if HUMAN_RE.search(text) or money:
            c["handoff_until"] = now + HANDOFF_SEC; self.state["stats"]["handoff"] += 1
            cfg = self.state["cfg"]
            self.send(chat_id, (cfg.get("money") or TXT_MONEY) if money and not HUMAN_RE.search(text) else (cfg.get("handoff") or TXT_HANDOFF), conn_id)
            self.notify_admin(user, text, "សំណួរលុយ/Order" if money else "ស្នើជួប admin", key, force=True)
            return self._done(c, now)
        reply = None; used_ai = False
        if self.price_lookup and PRICE_RE.search(text):
            try: reply = self.price_lookup(text)
            except Exception: log.exception("price_lookup")
        reply = reply or self.faq_match(text)
        if not reply and not self.state["cfg"].get("ai_off") and (self.groq or self.gemini or getattr(self, "openai_key", None)):
            reply = self.ai_reply(text); used_ai = bool(reply)
        if not reply:
            reply = self.state["cfg"].get("fallback") or TXT_FALLBACK
            why = ("\n⚠️ AI បរាជ័យ៖\n" + self.last_ai_error[:600]) if (self.last_ai_error and (self.groq or self.gemini or self.openai_key)) else ""
            self.notify_admin(user, (text or "") + why, "bot មិនអាចឆ្លើយ", key)
        if first and not reply.startswith("សួស្តី"): reply = "សួស្តី! 👋\n" + reply
        c["greeted"] = now
        self.send(chat_id, reply, conn_id)
        if used_ai: self.state["stats"]["ai"] += 1
        self._done(c, now)


    # ---- ទិញ TikTok Khmer ក្នុងឆាត (ជ្រើស package → QR → Link) — លំហូរទូទាត់ពិតប្រើកូដដែលមានស្រាប់ក្នុង bot
    def buy_enabled(self):
        return bool(self.state["cfg"].get("buy_on")) and bool(self.buy.get("list")) and bool(self.buy.get("start"))

    def _pkg_lines(self, pk, idx=None):
        out = []
        for n, (slug, label, price, desc) in enumerate(pk, 1):
            n = idx[n - 1] if idx else n
            d = (desc or "").split("\n")[0].strip()
            out.append("%d) %s — $%.2f%s" % (n, label.replace("🇰🇭", "").strip(), price, ("\n    " + d) if d else ""))
        return "\n".join(out)

    def buy_begin(self, chat_id, c, conn_id):
        pk = self.buy["list"]()
        if not pk: return False
        c["buy"] = {"ts": time.time()}
        self.send(chat_id, "🛒 TikTok Khmer — តើអ្នកចង់បាន package តម្លៃប៉ុន្មាន? សូមជ្រើសរើស៖\n\n" + self._pkg_lines(pk) +
                  "\n\nឆ្លើយជា <លេខ> (ឧ. 2) ឬតម្លៃ (ឧ. 1.99)។ វាយ “ទេ” ដើម្បីបោះបង់។", conn_id)
        return True

    def buy_choose(self, chat_id, user, text, c, conn_id, key):
        """True បើសារនេះត្រូវបានគ្រប់គ្រងដោយលំហូរទិញ"""
        st = c.get("buy")
        if not st: return False
        if time.time() - st.get("ts", 0) > BUY_TTL:
            c.pop("buy", None); return False
        t = (text or "").strip()
        if CANCEL_RE.match(t):
            c.pop("buy", None); self.send(chat_id, "បានបោះបង់ ✅ បើចង់ទិញម្តងទៀត វាយ “ទិញ TikTok Khmer”។", conn_id); return True
        pk = self.buy["list"]()
        cand = st.get("cand") or list(range(1, len(pk) + 1))          # លេខ (1-based) ដែលកំពុងបង្ហាញ
        m = re.fullmatch(r"\$?\s*(\d+(?:\.\d{1,2})?)\s*\$?", t)
        if not m: return False                                        # មិនមែនជម្រើស → ឲ្យ logic ធម្មតាដំណើរការ
        val = m.group(1); pick = None
        if "." not in val and int(val) in cand:
            pick = [int(val)]
        if "." in val or pick is None:
            f = float(val)
            pick = [i for i in cand if abs(pk[i - 1][2] - f) < 0.005]
        if not pick:
            self.send(chat_id, "មិនមានជម្រើសនេះទេ។ សូមជ្រើសលេខ ឬតម្លៃក្នុងបញ្ជី ឬវាយ “ទេ”។\n\n" + self._pkg_lines([pk[i - 1] for i in cand], cand), conn_id); return True
        if len(pick) > 1:
            st["cand"] = pick
            self.send(chat_id, "មាន package ច្រើនតម្លៃនេះ សូមជ្រើសលេខ៖\n\n" + self._pkg_lines([pk[i - 1] for i in pick], pick), conn_id); return True
        slug, label, price, _d = pk[pick[0] - 1]
        c.pop("buy", None)
        try:
            res = self.buy["start"](user.id, slug)
        except Exception:
            log.exception("buy start"); res = None
        bu = ""
        try: bu = "@" + self.buy["bot_username"]()
        except Exception: bu = "@KaiJakLikeBot"
        if res == "qr":
            self.send(chat_id, "✅ បានជ្រើស៖ %s — $%.2f\n\n📲 ខ្ញុំបានផ្ញើ <b>QR ទូទាត់</b> ទៅក្នុង %s ហើយ។ សូមបើក %s ស្កេន QR ដើម្បីបង់។ ពេលបង់រួច bot នឹងសុំ <b>Link TikTok</b> របស់អ្នកដោយស្វ័យប្រវត្តិ។".replace("<b>", "").replace("</b>", "") % (label, price, bu, bu), conn_id)
        elif res == "link":
            self.send(chat_id, "✅ បានជ្រើស៖ %s — $%.2f\n\nលុយក្នុង Wallet របស់អ្នកគ្រប់គ្រាន់ហើយ។ សូមបើក %s ហើយផ្ញើ Link TikTok ដែល bot កំពុងសុំ។" % (label, price, bu), conn_id)
        else:
            self.send(chat_id, "សូមអភ័យទោស ខ្ញុំមិនអាចបង្កើតការទូទាត់បានទេ។ ខ្ញុំបានប្រាប់អ្នកគ្រប់គ្រងហើយ។", conn_id)
            self.notify_admin(user, "ទិញ %s ($%.2f) — បង្កើតការទូទាត់មិនបាន" % (label, price), "ទិញ TikTok Khmer បរាជ័យ", key, force=True)
            return True
        self.notify_admin(user, "ជ្រើស %s ($%.2f) → %s" % (label, price, "QR" if res == "qr" else "មាន Balance"), "🛒 ទិញ TikTok Khmer", key, force=True)
        return True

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

    # ---- admin panel (inline)
    def panel_text(self):
        s, c = self.state["stats"], self.state["cfg"]
        return ("💬 <b>Chat Assistant</b>\n"
                "សភាព: %s\nឆ្លើយតែ user ដែលធ្លាប់ប្រើ bot: %s\nConnections: %d · FAQ: %d\n"
                "ឆ្លើយ %d (AI %d) · បញ្ជូន admin %d · មិនឆ្លើយ (មិនមែន user) %d\nAI: %s") % (
            "⏸ ផ្អាក" if self.state["paused"] else "▶️ ដំណើរការ", "បាទ/ចាស" if c.get("only_users", True) else "ទេ (គ្រប់គ្នា)",
            len(self.state["connections"]), len(self.faq), s["replied"], s["ai"], s["handoff"], s.get("ignored", 0),
            ("Gemini" if self.gemini else "Groq" if self.groq else ("OpenAI" if getattr(self, "openai_key", None) else "បិទ (ដាក់ Key ក្នុង panel)")) + (("\n⚠️ AI error ចុងក្រោយ: " + self.last_ai_error[:300]) if self.last_ai_error else ""))

    def panel_kb(self):
        from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton as B
        c = self.state["cfg"]; kb = InlineKeyboardMarkup(row_width=2)
        kb.add(B("▶️ បន្ត" if self.state["paused"] else "⏸ ផ្អាក", callback_data="ca:toggle"),
               B("👤 User only: " + ("ON" if c.get("only_users", True) else "OFF"), callback_data="ca:onlyusers"))
        kb.add(B("📋 FAQ", callback_data="ca:faq"), B("➕ បន្ថែម FAQ", callback_data="ca:addfaq"))
        kb.add(B("🏪 ព័ត៌មានហាង (AI)", callback_data="ca:info"), B("💬 សារ fallback", callback_data="ca:fallback"))
        kb.add(B("🙋 សារ admin", callback_data="ca:handoff"), B("💰 សារ លុយ/Order", callback_data="ca:money"))
        kb.add(B("🔑 Groq Key", callback_data="ca:groq"), B("🔑 OpenAI Key", callback_data="ca:openai"))
        kb.add(B("🌐 OpenAI Base", callback_data="ca:obase"), B("🧠 OpenAI Model", callback_data="ca:omodel"))
        kb.add(B("🔑 Gemini Key", callback_data="ca:gemini"), B("🧪 តេស្ត AI", callback_data="ca:testai"))
        kb.add(B("🤖 AI: " + ("OFF" if c.get("ai_off") else "ON"), callback_data="ca:aitoggle"), B("🛒 ទិញ: " + ("ON" if c.get("buy_on") else "OFF"), callback_data="ca:buytoggle"))
        kb.add(B("🔄 Refresh", callback_data="ca:home"))
        return kb

    def faq_kb(self):
        from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton as B
        kb = InlineKeyboardMarkup(row_width=1)
        for i, r in enumerate(self.faq[:40]):
            kb.add(B("🗑 %d. %s" % (i + 1, ", ".join(r["keywords"][:3])[:40]), callback_data="ca:del:%d" % i))
        kb.add(B("⬅️ ត្រឡប់", callback_data="ca:home"))
        return kb

    def show_panel(self, chat_id):
        self.bot.send_message(chat_id, self.panel_text(), parse_mode="HTML", reply_markup=self.panel_kb())

    PROMPTS = {"groq": ("groq_key", "🔑 ផ្ញើ <b>Groq API Key</b>។ ផ្ញើ - ដើម្បីលុប។"),
               "openai": ("openai_key", "🔑 ផ្ញើ <b>OpenAI-compatible API Key</b> (OpenAI/OpenRouter/xAI)។ ផ្ញើ - ដើម្បីលុប។"),
               "obase": ("openai_base", "🌐 ផ្ញើ <b>Base URL</b> ឧ. https://api.openai.com/v1"),
               "omodel": ("openai_model", "🧠 ផ្ញើ <b>Model</b> ឧ. gpt-4o-mini"),
               "gemini": ("gemini_key", "🔑 ផ្ញើ <b>Gemini API Key</b>។ ផ្ញើ - ដើម្បីលុប។"),
               "info": ("info", "🏪 ផ្ញើ <b>ព័ត៌មានហាង</b> ទាំងមូល (AI ប្រើតែអត្ថបទនេះ)។ កុំដាក់ key/លេខសម្ងាត់។"),
               "fallback": ("fallback", "💬 ផ្ញើសារ <b>fallback</b> (ពេល bot មិនយល់)។ ផ្ញើ - ដើម្បីប្រើលំនាំដើម។"),
               "handoff": ("handoff", "🙋 ផ្ញើសារដែលឆ្លើយពេលអតិថិជនសុំ admin។ ផ្ញើ - ដើម្បីប្រើលំនាំដើម។"),
               "money": ("money", "💰 ផ្ញើសារដែលឆ្លើយពេលអតិថិជនសួរអំពីលុយ/Order។ ផ្ញើ - ដើម្បីប្រើលំនាំដើម។"),
               "addfaq": ("faq_kw", "➕ ផ្ញើ <b>ពាក្យគន្លឹះ</b> (ញែកដោយ ,) ឧ. <code>ម៉ោងធ្វើការ, open</code>")}

    def on_callback(self, call):
        uid = call.from_user.id
        if not self.is_admin(uid):
            self.bot.answer_callback_query(call.id, "🚫"); return
        parts = call.data.split(":"); a = parts[1] if len(parts) > 1 else "home"
        chat_id, mid = call.message.chat.id, call.message.message_id
        def edit(text, kb):
            try: self.bot.edit_message_text(text, chat_id, mid, parse_mode="HTML", reply_markup=kb)
            except Exception: self.bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=kb)
        if a == "testai":
            self.bot.answer_callback_query(call.id, "កំពុងសាក…")
            r = self.ai_reply("សួស្តី ហាងមានសេវាអ្វីខ្លះ?") if (self.groq or self.gemini or getattr(self, "openai_key", None)) else None
            self.bot.send_message(chat_id, ("✅ AI ដំណើរការ៖\n" + r[:500]) if r else
                                  ("❌ AI មិនឆ្លើយ។ មូលហេតុ៖ " + ((self.last_ai_error or "មិនទាន់មាន API key")[:900])))
            return
        if a == "toggle": self.state["paused"] = not self.state["paused"]; self.save(True)
        elif a == "aitoggle": self.state["cfg"]["ai_off"] = not self.state["cfg"].get("ai_off"); self.save(True)
        elif a == "buytoggle": self.state["cfg"]["buy_on"] = not self.state["cfg"].get("buy_on"); self.save(True)
        elif a == "onlyusers": self.state["cfg"]["only_users"] = not self.state["cfg"].get("only_users", True); self.save(True)
        elif a == "faq":
            edit("📋 <b>FAQ</b> (ចុចដើម្បីលុប)\n\n" + ("\n".join("%d. %s → %s" % (i + 1, ", ".join(r["keywords"][:4]), r["reply"][:40].replace("\n", " ")) for i, r in enumerate(self.faq[:40])) or "គ្មាន"), self.faq_kb())
            self.bot.answer_callback_query(call.id); return
        elif a == "del":
            try: self.faq.pop(int(parts[2])); _atomic_write(self.faq_file, json.dumps(self.faq, ensure_ascii=False, indent=2))
            except Exception: pass
            edit("📋 <b>FAQ</b> (ចុចដើម្បីលុប)", self.faq_kb()); self.bot.answer_callback_query(call.id, "🗑"); return
        elif a in self.PROMPTS:
            step, msg = self.PROMPTS[a]; self.wait[uid] = [step, {}]
            self.bot.answer_callback_query(call.id)
            if a == "info": msg += "\n\nបច្ចុប្បន្ន:\n<code>%s</code>" % self.info[:1500].replace("<", "&lt;")
            self.bot.send_message(chat_id, msg + "\n\n/cancel ដើម្បីបោះបង់", parse_mode="HTML"); return
        edit(self.panel_text(), self.panel_kb()); self.bot.answer_callback_query(call.id)

    def on_admin_text(self, m):
        uid = m.from_user.id; step, data = self.wait[uid]; t = (m.text or "").strip()
        if t.lower() in ("/cancel", "❌"):
            self.wait.pop(uid, None); self.bot.send_message(uid, "បានបោះបង់"); return self.show_panel(uid)
        cfgkey = {"fallback": "fallback", "handoff": "handoff", "money": "money"}
        if step == "info":
            self.info = t[:4000]; _atomic_write(self.info_file, self.info); done = "✅ បានរក្សាព័ត៌មានហាង"
        elif step in cfgkey:
            self.state["cfg"][cfgkey[step]] = "" if t == "-" else t[:1000]; self.save(True); done = "✅ បានរក្សា"
        elif step in ("groq_key", "gemini_key", "openai_key", "openai_base", "openai_model"):
            val = "" if t == "-" else t[:300]
            if step == "openai_base" and val and not val.lower().startswith("http"):
                self.bot.send_message(uid, "❌ Base URL ត្រូវចាប់ផ្តើមដោយ https://"); return
            if step == "openai_base" and not val: val = "https://api.openai.com/v1"
            if step == "openai_model" and not val: val = "gpt-4o-mini"
            self.state["cfg"][step] = val.rstrip("/") if step == "openai_base" else val
            self._refresh_ai_keys(); self.save(True)
            if step.endswith("_key"):
                try: self.bot.delete_message(m.chat.id, m.message_id)      # លុបសារដែលមាន key ចេញពីឆាត
                except Exception: pass
            done = "✅ បានរក្សា" + (" (សារ key ត្រូវបានលុបពីឆាត)" if step.endswith("_key") else "")
        elif step == "faq_kw":
            kw = [x.strip() for x in t.split(",") if x.strip()]
            if not kw: self.bot.send_message(uid, "❌ ត្រូវមានពាក្យយ៉ាងតិច១"); return
            self.wait[uid] = ["faq_reply", {"kw": kw}]; self.bot.send_message(uid, "✍️ ឥឡូវផ្ញើ <b>ចម្លើយ</b> សម្រាប់: " + ", ".join(kw), parse_mode="HTML"); return
        elif step == "faq_reply":
            self.faq.append({"keywords": data["kw"], "reply": t[:1500]}); _atomic_write(self.faq_file, json.dumps(self.faq, ensure_ascii=False, indent=2)); done = "✅ បានបន្ថែម FAQ (សរុប %d)" % len(self.faq)
        else:
            done = "?"
        self.wait.pop(uid, None); self.bot.send_message(uid, done); self.show_panel(uid)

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


def install(bot, data_dir, is_admin, admin_id=0, is_user=None, price_lookup=None, buy=None):
    """ហៅម្តងក្រោយបង្កើត `bot` — ត្រូវហៅមុន handler ទូទៅ ដើម្បីឲ្យពាក្យបញ្ជា /ca_* ចាប់បាន។"""
    if os.getenv("CHAT_ASSISTANT", "1").strip() == "0":
        return None
    ca = ChatAssistant(bot, data_dir, is_admin, admin_id, is_user, price_lookup, buy)
    global _INSTANCE
    _INSTANCE = ca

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
    @bot.message_handler(func=lambda m: bool(m.from_user) and m.from_user.id in ca.wait and is_admin(m.from_user.id) and bool(getattr(m, "text", None)))
    @_guard
    def _wait(m): ca.on_admin_text(m)

    @bot.message_handler(func=lambda m: bool(m.from_user) and bool(getattr(m, "text", None)) and is_admin(m.from_user.id)
                         and (m.text.strip().split("@")[0].lower() == "/ca" or "Chat Assistant" in m.text))
    @_guard
    def _open(m): ca.show_panel(m.chat.id)

    @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("ca:"))
    @_guard
    def _cb(c): ca.on_callback(c)

    log.info("Chat Assistant ដំណើរការ (FAQ %d)", len(ca.faq))
    return ca
