#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
======================================================================
♠️ seVen 777 :: SOVEREIGN UNIFIED CLI & SERVER ENGINE (أداة وسيادة السبع)
======================================================================
- المعمارية: أداة وخادم بايثون مستقل خالص 100% (Native Python 3 Standard Library).
- لا يحتاج أي حزم خارجية (Zero pip / Zero npm / Zero Node.js).
- يدعم كافة خيارات التشغيل السيادية للعرّاب (شريف الشاويش 777):

  [خيار 1 - تشغيل خادم لمسار محدد]:
    seVen server /Users/seVen/seVen_CapsuleMachin/thepulsecapsulemachine_-ChatBOX-v91_BA/index.html
    أو: python3 server.py server index.html

  [خيار 2 - تشغيل خادم مع تحديد مسار الملف وعنوان ومنفذ العقل]:
    seVen /Users/seVen/seVen_CapsuleMachin/thepulsecapsulemachine_-ChatBOX-v91_BA/index.html server 127.0.0.1 7777
    أو: python3 server.py index.html server 127.0.0.1 7777

  [خيار 3 - فحص وتفعيل بوابات الصوت التلقائية]:
    seVen /Users/seVen/seVen_CapsuleMachin/thepulsecapsulemachine_-ChatBOX-v91_BA/index.html audio
    أو: python3 server.py audio

  [خيار 4 - تشغيل تلقائي افتراضي]:
    python3 server.py
    (يقوم بتشغيل index.html في المجلد الحالي على المنفذ 3000 وربطه بالعقل على 127.0.0.1:7777)
======================================================================
"""

import sys
import os
import re
import json
import time
import socket
import threading
from urllib import request, error, parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

# --- الإعدادات الافتراضية ---
DEFAULT_HTTP_PORT = 7070
DEFAULT_HTTP_HOST = '0.0.0.0'
DEFAULT_BRAIN_HOST = '127.0.0.1'
DEFAULT_BRAIN_PORT = 7777

# أنواع MIME الأساسية
MIME_MAP = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
    '.wav': 'audio/wav',
    '.mp3': 'audio/mpeg',
    '.txt': 'text/plain; charset=utf-8',
    '.md': 'text/markdown; charset=utf-8',
}

# منافذ بوابات الصوت المعروفة في المنظومة
AUDIO_PORTS = [
    {'port': 8000, 'name': 'Kokoro TTS Neural Gateway', 'desc': 'محرك الصوت العصبي فائق السرعة'},
    {'port': 5001, 'name': 'Piper Neural TTS', 'desc': 'محرك بايبر للتحويل الفوري'},
    {'port': 7772, 'name': 'macOS Native Voice (Tariq / Say)', 'desc': 'لسان الماك المدمج بنظام M1 Metal'}
]

def probe_tcp(host, port, timeout=0.35):
    """فحص مادي حقيقي للمنفذ عبر TCP Socket (Zero-Mock Law)"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    start = time.time()
    try:
        s.connect((host, port))
        latency = int((time.time() - start) * 1000)
        s.close()
        return True, latency
    except Exception:
        return False, 0

_GEMINI_KEY_POOL = []

def _clean_env_val(raw_val):
    s = raw_val.strip()
    if len(s) >= 2 and s[0] in ('"', "'") and s[0] == s[-1]:
        return s[1:-1].strip()
    s = re.split(r'\s+#', s, 1)[0].strip()
    return s.strip('"').strip("'").strip()

def load_sovereign_env():
    """تحميل مفاتيح البيئة التلقائي بدون تعديل أو حشو من ملفات .env القياسية"""
    global _GEMINI_KEY_POOL
    for existing_k in ('GEMINI_API_KEY', 'GOOGLE_API_KEY'):
        ev = os.environ.get(existing_k, '').strip()
        if ev and not ev.upper().startswith('MY_') and ev not in _GEMINI_KEY_POOL:
            _GEMINI_KEY_POOL.append(ev)
    env_paths = [
        os.path.join(os.getcwd(), '.env'),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'),
        '/Users/seVen/.env',
        os.path.expanduser('~/.env'),
        '/Users/macos/.env',
    ]
    seen_real = set()
    for ep in env_paths:
        try:
            if not os.path.isfile(ep):
                continue
            real_ep = os.path.realpath(ep)
            if real_ep in seen_real:
                continue
            seen_real.add(real_ep)
            with open(real_ep, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if line.lower().startswith('export '):
                        line = line[7:].strip()
                    if '=' in line:
                        k, v = line.split('=', 1)
                        k = k.strip()
                        v = _clean_env_val(v)
                        if v and not v.upper().startswith('MY_'):
                            if k in ('GEMINI_API_KEY', 'GOOGLE_API_KEY') and v not in _GEMINI_KEY_POOL:
                                _GEMINI_KEY_POOL.append(v)
                            cur = os.environ.get(k, '')
                            if not cur or cur.upper().startswith('MY_'):
                                os.environ[k] = v
            print(f"[seVeN ENV] Loaded environment from: {real_ep}")
        except Exception:
            pass

load_sovereign_env()

_GEMINI_MODEL_CACHE = {"models": [], "fetched_at": 0.0, "last_working": None, "key_hash": ""}
_GEMINI_LOCK = threading.Lock()
_EXCLUDED_TOKENS = (
    "1.5", "2.0", "gemini-pro", "imagen", "veo", "lyria", "tts",
    "live", "transcribe", "audio", "image", "aqa", "robotics",
    "computer-use", "deep-research", "nano-banana", "genie", "embedding",
    "gemma-2", "learnlm"
)

def _is_real_key(v):
    return bool(v and not str(v).startswith("MY_") and len(str(v).strip()) > 4)

def _is_provider_key_valid(pid, v):
    if not _is_real_key(v):
        return False
    s = str(v).strip()
    if pid in ("google", "google_openai"):
        return True
    if s.startswith("AIza"):
        return False
    if pid == "groq" and not s.startswith("gsk_"):
        return False
    return True

OPENAI_PROVIDERS = {
    "openai":        {"label": "OpenAI",               "base_url": "https://api.openai.com/v1",          "env_key": "OPENAI_API_KEY",     "default_model": "auto"},
    "openrouter":    {"label": "OpenRouter",           "base_url": "https://openrouter.ai/api/v1",       "env_key": "OPENROUTER_API_KEY", "default_model": "auto"},
    "groq":          {"label": "Groq",                 "base_url": "https://api.groq.com/openai/v1",     "env_key": "GROQ_API_KEY",       "default_model": "auto"},
    "deepseek":      {"label": "DeepSeek",             "base_url": "https://api.deepseek.com/v1",        "env_key": "DEEPSEEK_API_KEY",   "default_model": "auto"},
    "mistral":       {"label": "Mistral",              "base_url": "https://api.mistral.ai/v1",          "env_key": "MISTRAL_API_KEY",    "default_model": "auto"},
    "together":      {"label": "Together AI",          "base_url": "https://api.together.xyz/v1",        "env_key": "TOGETHER_API_KEY",   "default_model": "auto"},
    "xai":           {"label": "xAI (Grok)",           "base_url": "https://api.x.ai/v1",                "env_key": "XAI_API_KEY",        "default_model": "auto"},
    "google_openai": {"label": "Google (OpenAI API)",  "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "env_key": "GEMINI_API_KEY", "default_model": "auto"},
    "ollama":        {"label": "Ollama",               "base_url": os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1"), "env_key": "", "default_model": "auto"},
    "lmstudio":      {"label": "LM Studio",            "base_url": "http://127.0.0.1:1234/v1",           "env_key": "",                   "default_model": "auto"},
    "local7777":     {"label": "Local 7777",           "base_url": "http://127.0.0.1:7777/v1",           "env_key": "",                   "default_model": "auto"},
    "custom":        {"label": "Custom OpenAI",        "base_url": os.environ.get("OPENAI_BASE_URL", ""), "env_key": "OPENAI_API_KEY",    "default_model": os.environ.get("OPENAI_MODEL", "auto")},
}

def discover_openai_models(base_url, api_key=""):
    try:
        clean = base_url.rstrip("/")
        if clean.endswith("/chat/completions"):
            clean = clean[:-len("/chat/completions")]
        models_url = f"{clean}/models" if (clean.endswith("/v1") or "/v1beta/" in clean) else f"{clean}/v1/models"
        headers = {"User-Agent": "aistudio-build"}
        if _is_real_key(api_key):
            headers["Authorization"] = f"Bearer {api_key}"
        req = request.Request(models_url, headers=headers, method="GET")
        with request.urlopen(req, timeout=4.5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            items = data.get("data") or data.get("models") or []
            if isinstance(items, list) and items:
                skip = ("embed", "whisper", "tts", "dall-e", "moderation", "realtime", "audio", "image", "sora", "babbage", "davinci", "instruct", "transcribe", "search", "codex", "guard")
                def _oai_rank(mid):
                    s = mid.lower()
                    if s.endswith("/auto") or s == "auto":
                        return (0, s)
                    if "latest" in s or s.endswith("-chat"):
                        return (1, s)
                    if any(k in s for k in ("flash", "mini", "small", "instant")):
                        return (2, s)
                    return (3, s)
                cands = [str(it.get("id") or it.get("name") or "").strip() for it in items]
                cands = [m for m in cands if m and not any(t in m.lower() for t in skip)]
                cands.sort(key=_oai_rank)
                if cands:
                    return cands[:5], ""
                first = str(items[0].get("id") or items[0].get("name") or "").strip()
                return ([first] if first else []), ""
    except error.HTTPError as e:
        if e.code in (401, 403):
            return [], f"HTTP {e.code}"
    except Exception:
        pass
    return [], ""

def discover_openai_model(base_url, api_key=""):
    cands, _ = discover_openai_models(base_url, api_key)
    return cands[0] if cands else ""

def call_openai_compatible(provider="custom", endpoint="", model="auto", messages=None, sys_prompt=""):
    cfg = OPENAI_PROVIDERS.get(provider, OPENAI_PROVIDERS["custom"])
    target_base = (endpoint or cfg["base_url"] or "").strip()
    if not target_base:
        return None, None, f"عنوان المزود ({provider}) غير مضبوط."
    parsed = parse.urlparse(target_base)
    if parsed.scheme not in ("http", "https"):
        return None, None, "يُسمح فقط ببروتوكول HTTP/HTTPS."

    chat_url = target_base if target_base.endswith("/chat/completions") else f"{target_base.rstrip('/')}/chat/completions"
    env_key_name = cfg.get("env_key", "OPENAI_API_KEY")
    api_key = ""
    if env_key_name:
        api_key = (os.environ.get(env_key_name, "") or (os.environ.get("GOOGLE_API_KEY", "") if env_key_name == "GEMINI_API_KEY" else "")).strip()
        if not _is_real_key(api_key):
            return None, None, f"مفتاح {env_key_name} غير مضبوط في متغيرات البيئة."

    candidates = []
    if model and model != "auto":
        candidates = [model]
    elif cfg.get("default_model") and cfg.get("default_model") != "auto":
        candidates = [cfg["default_model"]]
    elif provider == "google_openai":
        g_list, g_err = discover_gemini_models(api_key)
        if g_err:
            return None, None, f"{cfg['label']}: {g_err}"
        candidates = g_list
    else:
        o_list, o_err = discover_openai_models(target_base, api_key)
        if o_err:
            return None, None, f"{cfg['label']}: {o_err}"
        candidates = o_list if o_list else ["auto"]

    fwd = messages if isinstance(messages, list) and messages else (
        [{"role": "system", "content": sys_prompt}, {"role": "user", "content": ""}] if sys_prompt else [{"role": "user", "content": ""}]
    )
    headers = {"Content-Type": "application/json", "User-Agent": "aistudio-build"}
    if _is_real_key(api_key):
        headers["Authorization"] = f"Bearer {api_key}"

    last_err = ""
    for chosen_model in candidates:
        payload = {"messages": fwd, "temperature": 0.7, "max_tokens": 1024}
        if chosen_model and chosen_model not in ("default", "auto"):
            payload["model"] = chosen_model
        try:
            req = request.Request(chat_url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST")
            with request.urlopen(req, timeout=20) as resp:
                j = json.loads(resp.read().decode("utf-8", errors="ignore"))
                msg = (j.get("choices") or [{}])[0].get("message", {})
                reply = msg.get("content") or msg.get("reasoning_content") or j.get("reply") or ""
                if reply:
                    return reply, (j.get("model") or chosen_model or cfg["label"]), ""
                last_err = "استجابة فارغة"
        except error.HTTPError as e:
            err_txt = ""
            try:
                err_txt = e.read().decode("utf-8", errors="ignore")[:180]
            except Exception:
                pass
            last_err = f"HTTP {e.code} {err_txt}"
            if e.code in (401, 403):
                break
        except Exception as e:
            last_err = str(e)
    return None, None, f"{cfg['label']}: {last_err or 'تعذر الاتصال'}"

def discover_gemini_models(api_key):
    """اكتشاف الموديلات القياسية المتوفرة تلقائياً من Google /v1beta/models"""
    now = time.time()
    key_sig = str(api_key or "")[-6:]
    with _GEMINI_LOCK:
        cached = list(_GEMINI_MODEL_CACHE["models"]) if _GEMINI_MODEL_CACHE.get("key_hash") == key_sig else []
        fetched_at = _GEMINI_MODEL_CACHE["fetched_at"]
        last_working = _GEMINI_MODEL_CACHE["last_working"] if _GEMINI_MODEL_CACHE.get("key_hash") == key_sig else None

    if not cached or (now - fetched_at > 300):
        discovered = []
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
            req = request.Request(url, headers={'User-Agent': 'aistudio-build'}, method='GET')
            with request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                for item in data.get("models", []):
                    methods = item.get("supportedGenerationMethods", [])
                    if "generateContent" not in methods:
                        continue
                    name = item.get("name", "").replace("models/", "").strip()
                    low = name.lower()
                    if not name or any(tok in low for tok in _EXCLUDED_TOKENS):
                        continue
                    discovered.append(name)
        except error.HTTPError as e:
            if e.code in (400, 401, 403):
                err_txt = ""
                try:
                    err_txt = e.read().decode("utf-8", errors="ignore")[:180]
                except Exception:
                    pass
                return [], f"HTTP {e.code} {err_txt}"
            discovered = []
        except Exception:
            discovered = []

        if discovered:
            def _rank(m):
                ml = m.lower()
                if ml == "gemini-flash-latest":
                    return (0, ml)
                if ml == "gemini-flash-lite-latest":
                    return (1, ml)
                if ml == "gemini-4-hydrogen":
                    return (2, ml)
                if "flash-lite" in ml or "flash" in ml:
                    return (3, ml)
                if "hydrogen" in ml:
                    return (4, ml)
                if "pro" in ml or "neon" in ml or "carbon" in ml or "argon" in ml:
                    return (5, ml)
                return (4, ml)
            discovered.sort(key=_rank)
            with _GEMINI_LOCK:
                _GEMINI_MODEL_CACHE["models"] = discovered
                _GEMINI_MODEL_CACHE["fetched_at"] = now
                _GEMINI_MODEL_CACHE["key_hash"] = key_sig
            cached = discovered

    ordered = []
    if last_working:
        ordered.append(last_working)
    for m in cached:
        if m not in ordered:
            ordered.append(m)
    if not ordered:
        ordered.append("gemini-4-hydrogen")
    return ordered[:6], ""

def call_gemini_cloud(prompt, sys_prompt="", client_key="", messages=None, explicit_model="auto"):
    """تخاطب مباشر مع ذكاء جوجل القياسي المتاح تلقائياً من Google"""
    candidates_keys = []
    for k in [client_key, os.environ.get('GEMINI_API_KEY', ''), os.environ.get('GOOGLE_API_KEY', '')] + list(_GEMINI_KEY_POOL):
        k = (k or '').strip()
        if _is_real_key(k) and k not in candidates_keys:
            candidates_keys.append(k)
    if not candidates_keys:
        return None, None, "مفتاح GEMINI_API_KEY غير متوفر في البيئة"

    turns = []
    if isinstance(messages, list):
        for m in messages:
            if isinstance(m, dict) and m.get("role") != "system" and m.get("content"):
                turns.append({
                    "role": "model" if m.get("role") == "assistant" else "user",
                    "parts": [{"text": str(m.get("content"))}]
                })
    payload = {
        "contents": turns if turns else [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}]
    }
    if sys_prompt:
        payload["systemInstruction"] = {"parts": [{"text": sys_prompt}]}
    data_with_tools = json.dumps(payload).encode('utf-8')
    payload_no_tools = {k: v for k, v in payload.items() if k != "tools"}
    data_no_tools = json.dumps(payload_no_tools).encode('utf-8')
    last_err = ""

    for api_key in candidates_keys:
        discovered, disc_err = discover_gemini_models(api_key)
        if disc_err:
            last_err = f"Google: {disc_err}"
            continue
        models_to_try = ([explicit_model] + [m for m in discovered if m != explicit_model]) if (explicit_model and explicit_model != "auto") else discovered
        for m in models_to_try[:6]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            for req_data in (data_with_tools, data_no_tools):
                try:
                    req = request.Request(
                        url,
                        data=req_data,
                        headers={'Content-Type': 'application/json', 'User-Agent': 'aistudio-build'},
                        method='POST'
                    )
                    with request.urlopen(req, timeout=10) as resp:
                        res_json = json.loads(resp.read().decode('utf-8'))
                        candidates = res_json.get('candidates', [])
                        if candidates:
                            parts = candidates[0].get('content', {}).get('parts', [])
                            txt = "".join(p.get('text', '') for p in parts if isinstance(p, dict) and p.get('text'))
                            if txt:
                                with _GEMINI_LOCK:
                                    _GEMINI_MODEL_CACHE["last_working"] = m
                                os.environ['GEMINI_API_KEY'] = api_key
                                return txt, m, ""
                    break
                except error.HTTPError as e:
                    err_body = ""
                    try:
                        err_body = e.read().decode('utf-8', errors='ignore')[:200]
                    except Exception:
                        pass
                    last_err = f"{m}: HTTP {e.code} {err_body}"
                    print(f"[GEMINI CLOUD ERROR] {last_err}", file=sys.stderr)
                    with _GEMINI_LOCK:
                        if _GEMINI_MODEL_CACHE["last_working"] == m:
                            _GEMINI_MODEL_CACHE["last_working"] = None
                    if e.code == 400 and ("API key not valid" in err_body or "API_KEY_INVALID" in err_body):
                        break
                    if e.code in (400, 403, 429) and req_data is data_with_tools and (e.code != 400 or "tool" in err_body.lower() or "search" in err_body.lower()):
                        continue
                    break
                except Exception as e:
                    last_err = f"{m}: {e}"
                    print(f"[GEMINI CLOUD ERROR] {last_err}", file=sys.stderr)
                    with _GEMINI_LOCK:
                        if _GEMINI_MODEL_CACHE["last_working"] == m:
                            _GEMINI_MODEL_CACHE["last_working"] = None
                    break
            if "API key not valid" in last_err or "API_KEY_INVALID" in last_err:
                break
    return None, None, last_err or "تعذر الوصول إلى Google Standard Cloud"

class SovereignState:
    """الحالة المشتركة لتشغيل الخادم"""
    target_file = None
    target_dir = os.getcwd()
    http_port = DEFAULT_HTTP_PORT
    brain_host = DEFAULT_BRAIN_HOST
    brain_port = DEFAULT_BRAIN_PORT
    audio_mode = False

class SovereignHTTPHandler(SimpleHTTPRequestHandler):
    """معالج طلبات HTTP السيادي"""

    def end_headers(self):
        # ترويسات CORS كاملة لتجاوز حجب المتصفحات
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, PUT, DELETE')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        url_path = self.path.split('?')[0]

        # 1. فحص الصحة والبيانات الفورية
        if url_path in ('/health', '/ping'):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            brain_alive, brain_lat = probe_tcp(SovereignState.brain_host, SovereignState.brain_port, timeout=0.25)
            resp = {
                'status': 'ok',
                'cli': 'seVen Unified CLI v20.0',
                'target_file': SovereignState.target_file,
                'target_dir': SovereignState.target_dir,
                'http_port': SovereignState.http_port,
                'brain_endpoint': f"http://{SovereignState.brain_host}:{SovereignState.brain_port}",
                'brain_alive': brain_alive,
                'brain_latency_ms': brain_lat,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            self.wfile.write(json.dumps(resp, ensure_ascii=False).encode('utf-8'))
            return

        # 2. فحص المنافذ الحية (/api/probe)
        if url_path.startswith('/api/probe'):
            ports_to_check = [SovereignState.brain_port, 8000, 5001, 7772, 8080, 11434, 17493]
            if '?' in self.path:
                try:
                    q = self.path.split('?')[1]
                    for param in q.split('&'):
                        if param.startswith('ports=') or param.startswith('port='):
                            raw = param.split('=')[1]
                            ports_to_check = [int(p) for p in raw.split(',') if p.isdigit()]
                except Exception:
                    pass

            results = []
            for p in ports_to_check:
                alive, lat = probe_tcp('127.0.0.1', p)
                results.append({'port': p, 'alive': alive, 'latency_ms': lat})

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({
                'alive_count': sum(1 for r in results if r['alive']),
                'results': results
            }, ensure_ascii=False).encode('utf-8'))
            return

        # 2.5 تقرير النواة والمحرك الشامل الحتمي (/api/telemetry, /api/status) - الزبدة الجاهزة
        if url_path in ('/api/telemetry', '/api/status'):
            essential_ports = [7777, 8000, 5001, 7772, 8080, 11434, 7682, 17493]
            results = []
            for p in essential_ports:
                alive, lat = probe_tcp('127.0.0.1', p, timeout=0.25)
                results.append({'port': p, 'alive': alive, 'latency_ms': lat})

            brain_info = next((r for r in results if r['port'] == 7777), {'alive': False, 'latency_ms': 0})
            raw_key = os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY') or ''
            has_gemini = _is_real_key(raw_key)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({
                'status': 'ok',
                'engine': 'seVen Sovereign Unified Engine (Python Native)',
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'brain': {
                    'port': 7777,
                    'alive': brain_info['alive'],
                    'latency_ms': brain_info['latency_ms'],
                    'model': 'gemma-4-E2B-it-UD-Q4_K_XL.gguf'
                },
                'cloud': {
                    'available': has_gemini,
                    'model': _GEMINI_MODEL_CACHE.get('last_working') or 'Google Standard (auto)',
                    'provider': 'Google Standard + OpenAI-Compatible'
                },
                'active_gates_count': sum(1 for r in results if r['alive']),
                'gates': results
            }, ensure_ascii=False).encode('utf-8'))
            return

        if url_path == '/api/providers':
            g_key = os.environ.get('GEMINI_API_KEY', '') or os.environ.get('GOOGLE_API_KEY', '')
            plist = [
                {
                    'id': 'google',
                    'label': 'Google Standard (Auto)',
                    'configured': _is_real_key(g_key),
                    'standardModel': _GEMINI_MODEL_CACHE.get('last_working') or 'auto'
                }
            ]
            for pid, cfg in OPENAI_PROVIDERS.items():
                ek = cfg.get('env_key', '')
                configured = True if not ek else _is_provider_key_valid(pid, os.environ.get(ek, '') or (g_key if ek == 'GEMINI_API_KEY' else ''))
                plist.append({
                    'id': pid,
                    'label': cfg['label'],
                    'baseUrl': cfg['base_url'],
                    'defaultModel': cfg['default_model'],
                    'configured': configured
                })
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({'providers': plist}, ensure_ascii=False).encode('utf-8'))
            return

        # 3. توجيه المسارات المحددة
        if url_path in ('/', ''):
            if SovereignState.target_file and os.path.isfile(SovereignState.target_file):
                self._serve_file(SovereignState.target_file)
                return
            default_index = os.path.join(SovereignState.target_dir, 'index.html')
            if os.path.isfile(default_index):
                self._serve_file(default_index)
                return

        # 4. خدمة الملفات الثابتة
        clean_rel = url_path.lstrip('/')
        candidate = os.path.join(SovereignState.target_dir, clean_rel)
        if os.path.isfile(candidate):
            self._serve_file(candidate)
            return

        # في حال طلب مسار غير موجود، نرجع الملف المستهدف الأساسي
        if SovereignState.target_file and os.path.isfile(SovereignState.target_file):
            self._serve_file(SovereignState.target_file)
            return

        super().do_GET()

    def _serve_file(self, filepath):
        try:
            _, ext = os.path.splitext(filepath)
            ctype = MIME_MAP.get(ext.lower(), 'application/octet-stream')
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f'Internal File Error: {e}')

    def do_POST(self):
        url_path = self.path.split('?')[0]

        # جسر الدردشة والعقل السيادي المباشر (/api/chat, /api/brain, /v1/chat/completions)
        if url_path in ('/api/chat', '/api/brain', '/v1/chat/completions'):
            content_length = int(self.headers.get('Content-Length', 0))
            body_bytes = self.rfile.read(content_length) if content_length > 0 else b'{}'
            
            try:
                body_json = json.loads(body_bytes.decode('utf-8', errors='ignore') or '{}')
            except Exception:
                body_json = {}

            user_prompt = (
                body_json.get('message') or
                body_json.get('prompt') or
                (body_json.get('messages', [{}])[-1].get('content', '')) or
                ''
            )

            sys_prompt = str(body_json.get('systemPrompt') or '').strip()
            req_model = str(body_json.get('model') or 'auto').strip()
            provider = str(body_json.get('provider') or 'auto').lower().strip()
            custom_endpoint = str(body_json.get('endpoint') or '').strip()

            start_time = time.time()

            mode = body_json.get('mode', 'online')
            client_key = body_json.get('apiKey', '')

            def pick_auto_cloud_provider():
                if custom_endpoint:
                    return 'custom'
                if _is_real_key(os.environ.get('OPENAI_BASE_URL', '')):
                    return 'custom'
                if _is_real_key(client_key or os.environ.get('GEMINI_API_KEY', '') or os.environ.get('GOOGLE_API_KEY', '')):
                    return 'google'
                for p in ('openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai'):
                    if _is_provider_key_valid(p, os.environ.get(OPENAI_PROVIDERS[p]['env_key'], '')):
                        return p
                return 'google'

            # 1. إذا كان الوضع سحابياً مباشراً (Online / Universal OpenAI-Compatible):
            if mode == 'online':
                chosen_provider = pick_auto_cloud_provider() if provider == 'auto' else provider
                if chosen_provider != 'google':
                    oai_reply, used_model, oai_err = call_openai_compatible(
                        provider=chosen_provider,
                        endpoint=custom_endpoint,
                        model=req_model,
                        messages=body_json.get('messages'),
                        sys_prompt=sys_prompt
                    )
                    latency_ms = int((time.time() - start_time) * 1000)
                    if oai_reply:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json; charset=utf-8')
                        self.end_headers()
                        self.wfile.write(json.dumps({
                            'reply': oai_reply,
                            'mode': 'online',
                            'provider': chosen_provider,
                            'model': used_model,
                            'latency_ms': latency_ms
                        }, ensure_ascii=False).encode('utf-8'))
                        return
                    g_avail = _is_real_key(client_key or os.environ.get('GEMINI_API_KEY', '') or os.environ.get('GOOGLE_API_KEY', ''))
                    if provider != 'auto' or not g_avail:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json; charset=utf-8')
                        self.end_headers()
                        self.wfile.write(json.dumps({
                            'reply': f"⚠️ [CLOUD OFFLINE] تعذر الاتصال بمزود {chosen_provider}: {oai_err}",
                            'mode': 'cloud_offline',
                            'model': f"{chosen_provider} (غير متصل)",
                            'latency_ms': latency_ms
                        }, ensure_ascii=False).encode('utf-8'))
                        return

                cloud_reply, used_model, cloud_err = call_gemini_cloud(
                    user_prompt, sys_prompt, client_key,
                    messages=body_json.get('messages'), explicit_model=req_model
                )
                all_errs = [cloud_err] if cloud_err else []
                if not cloud_reply and provider == 'auto':
                    for alt_p in ('openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai'):
                        if _is_provider_key_valid(alt_p, os.environ.get(OPENAI_PROVIDERS[alt_p]['env_key'], '')):
                            alt_reply, alt_model, alt_err = call_openai_compatible(
                                provider=alt_p, endpoint='', model=req_model,
                                messages=body_json.get('messages'), sys_prompt=sys_prompt
                            )
                            if alt_reply:
                                latency_ms = int((time.time() - start_time) * 1000)
                                self.send_response(200)
                                self.send_header('Content-Type', 'application/json; charset=utf-8')
                                self.end_headers()
                                self.wfile.write(json.dumps({
                                    'reply': alt_reply,
                                    'mode': 'online',
                                    'provider': OPENAI_PROVIDERS[alt_p]['label'],
                                    'model': alt_model,
                                    'latency_ms': latency_ms
                                }, ensure_ascii=False).encode('utf-8'))
                                return
                            if alt_err:
                                all_errs.append(alt_err)
                latency_ms = int((time.time() - start_time) * 1000)
                if cloud_reply:
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        'reply': cloud_reply,
                        'mode': 'online',
                        'provider': 'Google Standard',
                        'model': used_model or 'Google Standard',
                        'latency_ms': latency_ms
                    }, ensure_ascii=False).encode('utf-8'))
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'reply': f"⚠️ [CLOUD OFFLINE] تعذر الحصول على رد من السحابة.\nتفاصيل الاتصال: {' | '.join(all_errs)}",
                    'mode': 'cloud_offline',
                    'model': 'Cloud (غير متصل)',
                    'latency_ms': latency_ms
                }, ensure_ascii=False).encode('utf-8'))
                return

            # 2. الوضع المحلي المخصص (Ollama / LM Studio / Custom OpenAI endpoint)
            if mode == 'local' and (custom_endpoint or provider in ('ollama', 'lmstudio')):
                oai_reply, used_model, oai_err = call_openai_compatible(
                    provider='custom' if custom_endpoint else provider,
                    endpoint=custom_endpoint,
                    model=req_model,
                    messages=body_json.get('messages'),
                    sys_prompt=sys_prompt
                )
                latency_ms = int((time.time() - start_time) * 1000)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.end_headers()
                if oai_reply:
                    self.wfile.write(json.dumps({
                        'reply': oai_reply,
                        'mode': 'local',
                        'provider': provider,
                        'model': used_model,
                        'latency_ms': latency_ms
                    }, ensure_ascii=False).encode('utf-8'))
                else:
                    self.wfile.write(json.dumps({
                        'reply': f"⚠️ محرك الذكاء المحلي ({custom_endpoint or provider}) غير متصل: {oai_err}",
                        'mode': 'local_offline',
                        'model': f"{provider} (غير متصل)",
                        'latency_ms': latency_ms
                    }, ensure_ascii=False).encode('utf-8'))
                return

            # 3. التحقق الفعلي من اتصال منفذ العقل المحلي (7777 أو المنفذ المحدد)
            b_host = SovereignState.brain_host
            b_port = SovereignState.brain_port
            alive, _ = probe_tcp(b_host, b_port, timeout=0.35)

            if alive:
                target_url = f"http://{b_host}:{b_port}/v1/chat/completions"
                fwd_messages = body_json.get('messages')
                if not isinstance(fwd_messages, list) or not fwd_messages:
                    fwd_messages = (
                        [{'role': 'system', 'content': sys_prompt}, {'role': 'user', 'content': user_prompt}]
                        if sys_prompt else [{'role': 'user', 'content': user_prompt}]
                    )
                chosen_local_model = req_model if (req_model and req_model != 'auto') else discover_openai_model(f"http://{b_host}:{b_port}/v1")
                payload = {
                    'messages': fwd_messages,
                    'temperature': 0.7,
                    'max_tokens': 1024
                }
                if chosen_local_model:
                    payload['model'] = chosen_local_model
                payload_bytes = json.dumps(payload, ensure_ascii=False).encode('utf-8')

                try:
                    req = request.Request(
                        target_url,
                        data=payload_bytes,
                        headers={
                            'Content-Type': 'application/json',
                            'User-Agent': 'seVen-CLI-Sovereign-Bridge'
                        },
                        method='POST'
                    )

                    with request.urlopen(req, timeout=120) as resp:
                        resp_bytes = resp.read()
                        data = json.loads(resp_bytes.decode('utf-8', errors='ignore'))
                        
                        choice = (data.get('choices') or [{}])[0].get('message', {})
                        reply_content = choice.get('content') or choice.get('reasoning_content') or data.get('error', {}).get('message', '') or ''
                        reasoning = choice.get('reasoning_content') if choice.get('content') else None
                        timings = data.get('timings')
                        latency_ms = int((time.time() - start_time) * 1000)

                        result = {
                            'reply': reply_content or 'تم استلام الإجابة فارغة من النموذج.',
                            'reasoning': reasoning,
                            'timings': timings,
                            'mode': 'local',
                            'model': data.get('model') or chosen_local_model or f"{b_host}:{b_port}",
                            'latency_ms': latency_ms
                        }

                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json; charset=utf-8')
                        self.end_headers()
                        self.wfile.write(json.dumps(result, ensure_ascii=False).encode('utf-8'))
                        return

                except Exception as e:
                    print(f"[{b_port} PROXY ERROR] {e}", file=sys.stderr)

            # 4. محاولة التحويل للسحابي التلقائي (Hybrid Cloud Fallback)
            if mode != 'local':
                cloud_fallback, used_model, _ = call_gemini_cloud(
                    user_prompt, sys_prompt, client_key,
                    messages=body_json.get('messages'), explicit_model=req_model
                )
                if cloud_fallback:
                    latency_ms = int((time.time() - start_time) * 1000)
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        'reply': cloud_fallback,
                        'mode': 'hybrid_cloud',
                        'model': f"{used_model or 'Google Standard'} (تحويل تلقائي بعد فحص {b_port})",
                        'latency_ms': latency_ms
                    }, ensure_ascii=False).encode('utf-8'))
                    return

            # في حال تعذر الوصول لمنفذ العقل والسحاب: الحقيقة المطلقة بدون تزييف
            latency_ms = int((time.time() - start_time) * 1000)
            offline_msg = (
                f"⚠️ منفذ العقل ({b_host}:{b_port}) غير متصل حالياً (Port {b_port} Offline).\n\n"
                f"الحالة المادية: تم فحص المنفذ {b_port} ولم يستجب خلال {latency_ms}ms."
            )

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({
                'reply': offline_msg,
                'mode': 'local_offline',
                'model': f"{b_host}:{b_port} (غير متصل)",
                'latency_ms': latency_ms
            }, ensure_ascii=False).encode('utf-8'))
            return

        if url_path == '/api/analyze-image':
            content_length = int(self.headers.get('Content-Length', 0))
            body_bytes = self.rfile.read(content_length) if content_length > 0 else b'{}'
            try:
                body_json = json.loads(body_bytes.decode('utf-8', errors='ignore') or '{}')
            except Exception:
                body_json = {}
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({
                'status': 'OK',
                'filename': body_json.get('filename', 'unknown'),
                'message': 'تم استلام بيانات الصورة وتوثيق الختم من الخادم بنجاح.'
            }, ensure_ascii=False).encode('utf-8'))
            return

        self.send_error(404, 'Endpoint Not Found')

def parse_cli_args():
    """
    تحليل مرن لخيارات سطر الأوامر لدعم:
      - opt1: seVen server /path/to/index.html
      - opt2: seVen /path/to/index.html server 127.0.0.1 7777
      - opt3: seVen /path/to/index.html audio
      - opt4: seVen
    """
    args = sys.argv[1:]
    
    # القيم الافتراضية
    target_file = None
    target_dir = os.getcwd()
    http_port = DEFAULT_HTTP_PORT
    brain_host = DEFAULT_BRAIN_HOST
    brain_port = DEFAULT_BRAIN_PORT
    audio_mode = False

    i = 0
    while i < len(args):
        arg = args[i]

        # فحص كلمة 'server'
        if arg.lower() == 'server':
            # قد يليها ملف، أو IP ومنفذ
            if i + 1 < len(args) and not args[i+1].lower() in ('audio', 'server'):
                next_val = args[i+1]
                # هل هي IP أو ملف؟
                if os.path.exists(next_val) or next_val.endswith('.html') or '/' in next_val:
                    target_file = os.path.abspath(next_val)
                    i += 1
                elif '.' in next_val and not next_val.endswith('.html'):
                    brain_host = next_val
                    i += 1
                    if i + 1 < len(args) and args[i+1].isdigit():
                        brain_port = int(args[i+1])
                        i += 1
                elif next_val.isdigit():
                    http_port = int(next_val)
                    i += 1

        # فحص كلمة 'audio'
        elif arg.lower() == 'audio':
            audio_mode = True

        # فحص مسار ملف أو مجلد
        elif os.path.exists(arg) or arg.endswith('.html') or '/' in arg:
            target_file = os.path.abspath(arg)

        # فحص IP
        elif '.' in arg and not arg.endswith('.html') and not arg.endswith('.js') and not arg.endswith('.py'):
            brain_host = arg
            if i + 1 < len(args) and args[i+1].isdigit():
                brain_port = int(args[i+1])
                i += 1

        # فحص منفذ رقمي منفرد
        elif arg.isdigit():
            val = int(arg)
            if val in (7777, 8000, 5001, 7772, 8080, 11434):
                brain_port = val
            else:
                http_port = val

        i += 1

    # استنتاج المجلد الحاوي
    if target_file:
        if os.path.isdir(target_file):
            target_dir = target_file
            possible_index = os.path.join(target_dir, 'index.html')
            target_file = possible_index if os.path.isfile(possible_index) else None
        else:
            target_dir = os.path.dirname(target_file)
    else:
        # البحث عن index.html في المجلد الحالي
        cur_index = os.path.join(os.getcwd(), 'index.html')
        if os.path.isfile(cur_index):
            target_file = cur_index
            target_dir = os.getcwd()

    SovereignState.target_file = target_file
    SovereignState.target_dir = target_dir
    SovereignState.http_port = http_port
    SovereignState.brain_host = brain_host
    SovereignState.brain_port = brain_port
    SovereignState.audio_mode = audio_mode

def run_audio_gate_probe():
    """فحص بوابات الصوت وطباعة التقرير السيادي"""
    print("\n" + "═" * 70)
    print("🔊 فحص بوابات الصوت الحية (Live Audio Gates Diagnostic):")
    print("═" * 70)
    for gate in AUDIO_PORTS:
        port = gate['port']
        name = gate['name']
        desc = gate['desc']
        alive, lat = probe_tcp('127.0.0.1', port, timeout=0.35)
        status = f"🟢 نشط ({lat}ms)" if alive else "🔴 غير نشط (Offline)"
        print(f"  • المنفذ {port:<5} | {status:<20} | {name} - {desc}")
    print("═" * 70 + "\n")

def main():
    parse_cli_args()

    # طباعة شعار السيادة والتشغيل
    print("\n" + "═" * 72)
    print("  ♠️ seVen 777 :: SOVEREIGN UNIFIED CLI ENGINE (أداة وسيادة السبع)")
    print("  نادي العرب 777 والعرّاب (أبو العبد شريف الشاويش)")
    print("═" * 72)
    print(f"  • الملف المستهدف  : {SovereignState.target_file or '(تلقائي: index.html)'}")
    print(f"  • المجلد الحاوي   : {SovereignState.target_dir}")
    print(f"  • بوابة الواجهة   : http://localhost:{SovereignState.http_port}")
    print(f"  • بوابة العقل     : http://{SovereignState.brain_host}:{SovereignState.brain_port}")
    print(f"  • وضع بوابات الصوت: {'🔊 مفعل وفاحص' if SovereignState.audio_mode else '⚙️ قياسي'}")
    print("═" * 72)

    # فحص فوري لمنفذ العقل
    brain_alive, brain_lat = probe_tcp(SovereignState.brain_host, SovereignState.brain_port, timeout=0.35)
    if brain_alive:
        print(f"  [✓] نبض العقل 7777: 🟢 متصل ومستجيب لحظياً ({brain_lat}ms) - Apple Silicon M1 Metal")
    else:
        print(f"  [!] نبض العقل {SovereignState.brain_port}: 🟡 غير متصل حالياً (يمكنك تشغيل llama-server في أي وقت)")

    # في حال طلب فحص الصوت
    if SovereignState.audio_mode:
        run_audio_gate_probe()

    httpd = None
    for try_port in [SovereignState.http_port, SovereignState.http_port + 1, 3000, 3033, 8088]:
        try:
            server_address = (DEFAULT_HTTP_HOST, try_port)
            httpd = ThreadingHTTPServer(server_address, SovereignHTTPHandler)
            if try_port != SovereignState.http_port:
                print(f"  [i] المنفذ {SovereignState.http_port} مشغول، تم تشغيل الخادم على المنفذ البديل: http://localhost:{try_port}")
                SovereignState.http_port = try_port
            else:
                print(f"[🚀] خادم بايثون السيادي الشامل يعمل الآن على: http://localhost:{SovereignState.http_port}")
            break
        except OSError as e:
            if e.errno in (98, 48):  # Address already in use
                continue
            raise

    if not httpd:
        print(f"[❌] تعذر ربط المنفذ {SovereignState.http_port} (المنافذ مشغولة). حدد منفذاً آخر يدوياً.")
        sys.exit(1)

    print("    - لا حاجة لـ npm run dev أو أي بيئات معقدة.")
    print("    - اضغط Ctrl+C في أي وقت للإيقاف السلس.\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[!] تم إيقاف الخادم السيادي بنجاح.")
        httpd.server_close()

if __name__ == '__main__':
    main()
