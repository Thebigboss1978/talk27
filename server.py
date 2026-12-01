#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
outbox1product :: SOVEREIGN KNOWLEDGE, SKILLS, INFO & REPORTS BRIDGE (:7782)
TIME STAMP : 2026-11-30T15:35:00-08:00
VERSION    : v1.0.0-OUTBOX1-GATE-7782
PORT       : 7782 (override via SEVEN_KNOWLEDGE_GATE_PORT)
PRINCIPLE  : Pure Python 3 stdlib only. Zero external pip dependencies.
             1) Auto-Discovers paths across ./ , ../seVen_Root_knowledge_Gates ,
                /Users/seVen/seVen_Root_knowledge_Gates , and CWD — NEVER stops
                if launched from another folder or missing a single path.
             2) Serves main outbox1product/index.html at `/` + portal `./pages/*`.
             3) Exposes Knowledge, Skills, Information & Reports as a Service
                at http://127.0.0.1:7782/v1/* + Blank-Persona LLM Router.
             4) Bridges reports & spoken summaries directly to Ambient :7780.
================================================================================
"""

from __future__ import annotations

import datetime
import hashlib
import json
import mimetypes
import os
import platform
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get("SEVEN_KNOWLEDGE_GATE_PORT", "7782"))

STOP_WORDS = {
    "في", "من", "علي", "عن", "الي", "مع", "كم", "ما", "هو", "هي", "هم", "هل",
    "ان", "لا", "لم", "لن", "قد", "كل", "هذا", "هذه", "ذلك", "تلك", "او", "ثم",
    "in", "on", "at", "to", "of", "for", "and", "or", "the", "is", "are", "what", "how",
}

WATCHED_PORTS: List[Tuple[int, str]] = [
    (7782, "Outbox1 Knowledge Gate"),
    (7780, "Ambient Voice"),
    (7781, "Agent7 Bridge"),
    (3000, "Carpet Express Server"),
    (7777, "Local llama.cpp Brain"),
    (7778, "Ear STT"),
    (7772, "Tongue TTS"),
    (8000, "Kokoro MLX Audio"),
    (5001, "Piper TTS"),
    (11434, "Ollama"),
    (1234, "LM Studio"),
]


def candidate_roots() -> List[Path]:
    """Build resilient ordered list of possible workspace/bundle roots without crashing."""
    raw = [
        SCRIPT_DIR,
        SCRIPT_DIR.parent,
        SCRIPT_DIR.parent / "seVen_Root_knowledge_Gates",
        Path.cwd(),
        Path.cwd() / "seVen_Root_knowledge_Gates",
        Path.cwd() / "outbox1product",
        Path("/Users/seVen/seVen_Root_knowledge_Gates"),
        Path("/Users/seVen/outbox1product"),
        Path("/Users/seVen/seVen-WebUI"),
        Path("/Users/macos/AlArab777"),
    ]
    seen: set[str] = set()
    out: List[Path] = []
    for p in raw:
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        key = str(rp)
        if key not in seen:
            seen.add(key)
            if rp.exists():
                out.append(rp)
    return out


def discover_asset(*rel_candidates: str, is_dir: bool = False) -> Optional[Path]:
    """Find first existing file or directory across all candidate roots."""
    for root in candidate_roots():
        for rel in rel_candidates:
            candidate = root / rel
            try:
                if is_dir and candidate.is_dir():
                    return candidate
                if (not is_dir) and candidate.is_file():
                    return candidate
            except OSError:
                continue
    return None


def build_discovery_map() -> Dict[str, Any]:
    """Never throws; reports every auto-discovered path for index, pages, docs & backend."""
    roots = [str(r) for r in candidate_roots()]
    index_html = discover_asset("index.html")
    pages_dir = discover_asset("pages", "public/pages", is_dir=True)
    pages_json = discover_asset("pages.json", "public/pages.json")
    theme_css = discover_asset("public/seVen_theme.css", "seVen_theme.css")
    corpus_7772 = discover_asset("7772.TXT")
    black_book = discover_asset("BLACK_BOOK.md")
    agents_md = discover_asset("AGENTS.md")
    malika_persona = discover_asset("PERSONA/MALIKA_PERSONA.md")
    arch_dir = discover_asset("ARCHITECTURE", is_dir=True)
    backend_dir = discover_asset("Backend", is_dir=True)
    carpet_index = discover_asset("Backend/seVen_MASTER_CARPET_INDEX.json", "seVen_MASTER_CARPET_INDEX.json")
    capsule_json = discover_asset("pages/CAPSULE.json", "public/pages/CAPSULE.json", "CAPSULE.json", "sovereign_config.json")

    portal_files: List[str] = []
    if pages_dir and pages_dir.is_dir():
        try:
            portal_files = sorted([f.name for f in pages_dir.iterdir() if f.is_file()])
        except OSError:
            portal_files = []

    return {
        "script_dir": str(SCRIPT_DIR),
        "cwd": str(Path.cwd()),
        "searched_roots": roots,
        "resolved": {
            "index_html": str(index_html) if index_html else None,
            "pages_dir": str(pages_dir) if pages_dir else None,
            "pages_json": str(pages_json) if pages_json else None,
            "theme_css": str(theme_css) if theme_css else None,
            "corpus_7772": str(corpus_7772) if corpus_7772 else None,
            "black_book": str(black_book) if black_book else None,
            "agents_md": str(agents_md) if agents_md else None,
            "malika_persona": str(malika_persona) if malika_persona else None,
            "architecture_dir": str(arch_dir) if arch_dir else None,
            "backend_dir": str(backend_dir) if backend_dir else None,
            "carpet_index": str(carpet_index) if carpet_index else None,
            "capsule_json": str(capsule_json) if capsule_json else None,
        },
        "portal_count": len(portal_files),
        "portal_files": portal_files,
    }


def normalize_ar_en(text: str) -> str:
    s = (text or "").lower()
    s = re.sub(r"[\u064B-\u065F\u0670]", "", s)
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def tokenize(text: str) -> List[str]:
    norm = normalize_ar_en(text)
    raw_tokens = re.findall(r"[\w\u0600-\u06FF]{2,}", norm)
    out: List[str] = []
    for tok in raw_tokens:
        if tok in STOP_WORDS:
            continue
        out.append(tok)
        if tok.startswith("ال") and len(tok) > 4:
            out.append(tok[2:])
    return out


class AutoKnowledgeStore:
    """Self-healing inverted keyword index auto-loaded from whatever knowledge paths exist."""

    def __init__(self) -> None:
        self.docs: Dict[str, Dict[str, Any]] = {}
        self.postings: Dict[str, Dict[str, float]] = defaultdict(dict)
        self.discovery: Dict[str, Any] = {}
        self.reload()

    def add_document(self, doc_id: str, title: str, content: str, source: str, category: str = "knowledge", weight: float = 1.0) -> None:
        if not content.strip():
            return
        self.docs[doc_id] = {
            "id": doc_id,
            "title": title,
            "content": content,
            "source": source,
            "category": category,
            "bytes": len(content.encode("utf-8", errors="ignore")),
        }
        for tok in tokenize(title):
            self.postings[tok][doc_id] = self.postings[tok].get(doc_id, 0.0) + (3.0 * weight)
        for tok in tokenize(content[:36000]):
            self.postings[tok][doc_id] = self.postings[tok].get(doc_id, 0.0) + (1.0 * weight)

    def reload(self) -> Dict[str, Any]:
        self.docs.clear()
        self.postings.clear()
        self.discovery = build_discovery_map()
        res = self.discovery["resolved"]

        single_files = [
            ("black_book", res.get("black_book"), "constitution", 1.5),
            ("agents_md", res.get("agents_md"), "constitution", 1.2),
            ("carpet_index", res.get("carpet_index"), "hardware", 1.3),
            ("capsule_json", res.get("capsule_json"), "capsule", 1.2),
            ("pages_json", res.get("pages_json"), "portals", 1.1),
            ("malika_persona", res.get("malika_persona"), "reference_persona", 1.0),
        ]
        for doc_id, path_str, cat, w in single_files:
            if path_str:
                p = Path(path_str)
                try:
                    self.add_document(doc_id, p.name, p.read_text(encoding="utf-8", errors="ignore"), str(p), category=cat, weight=w)
                except OSError:
                    pass

        arch_dir = res.get("architecture_dir")
        if arch_dir:
            for p in sorted(Path(arch_dir).glob("*.md")):
                try:
                    self.add_document(f"arch_{p.stem}", p.name, p.read_text(encoding="utf-8", errors="ignore"), str(p), category="architecture", weight=1.3)
                except OSError:
                    pass

        # Chunk 7772.TXT cleanly so deep knowledge queries match exact slices without slowness
        corpus = res.get("corpus_7772")
        if corpus:
            try:
                raw_7772 = Path(corpus).read_text(encoding="utf-8", errors="ignore")
                chunk_size = 18000
                for idx in range(0, min(len(raw_7772), 360000), chunk_size):
                    part_num = (idx // chunk_size) + 1
                    chunk = raw_7772[idx : idx + chunk_size]
                    self.add_document(
                        f"corpus_7772_part_{part_num}",
                        f"7772.TXT [Part {part_num}]",
                        chunk,
                        f"{corpus}#part={part_num}",
                        category="corpus_7772",
                        weight=1.1,
                    )
            except OSError:
                pass

        return {
            "docs": len(self.docs),
            "terms": len(self.postings),
            "discovery": self.discovery,
        }

    def query(self, q: str, limit: int = 5) -> List[Dict[str, Any]]:
        q_tokens = tokenize(q)
        if not q_tokens:
            return []
        scores: Dict[str, float] = defaultdict(float)
        for tok in q_tokens:
            if tok in self.postings:
                for doc_id, w in self.postings[tok].items():
                    scores[doc_id] += w
            elif len(tok) >= 3:
                for key, doc_map in self.postings.items():
                    if key.startswith(tok):
                        for doc_id, w in doc_map.items():
                            scores[doc_id] += w * 0.5
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:limit]
        results: List[Dict[str, Any]] = []
        for doc_id, score in ranked:
            doc = self.docs[doc_id]
            excerpt = extract_best_window(doc["content"], q_tokens, window=950)
            results.append({
                "id": doc_id,
                "title": doc["title"],
                "category": doc["category"],
                "source": doc["source"],
                "score": round(score, 2),
                "excerpt": excerpt,
            })
        return results


def extract_best_window(content: str, q_tokens: List[str], window: int = 950) -> str:
    low = normalize_ar_en(content)
    best_pos = 0
    for tok in q_tokens:
        idx = low.find(tok)
        if idx != -1:
            best_pos = max(0, idx - 180)
            break
    return content[best_pos : best_pos + window].strip()


STORE = AutoKnowledgeStore()


def probe_port(port: int, timeout: float = 0.22) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def build_serial_and_sha(label: str = "outbox1") -> Dict[str, str]:
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    raw = f"OUTBOX1|{platform.node()}|{platform.machine()}|{now_iso}|{label}|{len(STORE.docs)}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest().upper()
    return {
        "serialTag": f"OB1-{digest[:6]}",
        "shaShort": f"#{digest[-8:]}",
        "sha256": digest,
        "timestamp": now_iso,
    }


def detect_voice_language(text: str, explicit: Optional[str] = None) -> str:
    if explicit in ("ar", "en", "mix"):
        return explicit
    has_ar = bool(re.search(r"[\u0600-\u06FF]", text or ""))
    has_en = bool(re.search(r"[A-Za-z]", text or ""))
    if has_ar and has_en:
        return "mix"
    return "ar" if has_ar else "en"


def forward_ambient_voice(text: str, language: Optional[str] = None) -> Dict[str, Any]:
    lang = detect_voice_language(text, language)
    clean_text = re.sub(r"[*_`#>|]", " ", text or "")
    clean_text = re.sub(r"\s+", " ", clean_text).strip()[:750]
    if not clean_text:
        return {"accepted": False, "reason": "empty_text", "language": lang}
    if not probe_port(7780):
        return {
            "accepted": False,
            "reason": "port_7780_offline",
            "language": lang,
            "payload": {"text": clean_text, "language": lang},
        }
    body = json.dumps({"text": clean_text, "language": lang}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:7780/v1/ambient/speak",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            raw_resp = resp.read().decode("utf-8", errors="ignore")
            try:
                parsed = json.loads(raw_resp) if raw_resp else {}
            except Exception:
                parsed = {"raw": raw_resp}
            return {
                "accepted": bool(parsed.get("accepted", resp.status < 300)),
                "status": resp.status,
                "language": lang,
                "upstream": parsed,
                "payload": {"text": clean_text, "language": lang},
            }
    except Exception as exc:
        return {"accepted": False, "reason": str(exc), "language": lang, "payload": {"text": clean_text, "language": lang}}


def get_skills_catalog() -> Dict[str, Any]:
    disc = STORE.discovery
    portal_files = disc.get("portal_files", [])
    skills = [
        {
            "id": "skill_blank_persona_router",
            "name": "Blank-Persona LLM & Database Router",
            "endpoint": "/v1/route",
            "mode": "blank_persona_default",
            "description": "Forwards prompts to active LLM (:7777 or :3000/api/chat) with zero forced persona; optional database retrieval.",
        },
        {
            "id": "skill_inverted_knowledge_search",
            "name": "Inverted Keyword + Arabic Prefix Knowledge Search",
            "endpoint": "/v1/knowledge/query",
            "docs_indexed": len(STORE.docs),
            "terms_indexed": len(STORE.postings),
            "description": "Instant O(k) retrieval over 7772.TXT, BLACK_BOOK.md, ARCHITECTURE/*, and capsules.",
        },
        {
            "id": "skill_auto_path_discovery",
            "name": "Fault-Tolerant Auto Path Discovery",
            "endpoint": "/v1/discover",
            "roots_active": len(disc.get("searched_roots", [])),
            "description": "Resolves index, pages, docs, and Backend assets across multiple candidate roots without aborting on wrong cwd.",
        },
        {
            "id": "skill_pyramidal_reports",
            "name": "Top-Down Pyramidal Information & Reports Service",
            "endpoint": "/v1/reports",
            "description": "Emits structured JSON or Markdown status, port telemetry, knowledge coverage, and path audits.",
        },
        {
            "id": "skill_ambient_voice_dispatch",
            "name": "Ambient Voice :7780 Relay",
            "endpoint": "/v1/reports/speak",
            "upstream": "http://127.0.0.1:7780/v1/ambient/speak",
            "description": "Speaks generated reports or replies via Ambient Voice :7780 in ar, en, or mix.",
        },
        {
            "id": "skill_portal_gates_hub",
            "name": "Standalone HTML Portal Gates Hub",
            "endpoint": "/pages/<filename>",
            "portals_available": len(portal_files),
            "portals": portal_files,
            "description": "Serves discovered standalone tools (analyzer, gates, JSON_Gate, Sovereign_Vault, reader, summary).",
        },
    ]
    return {
        "service": "outbox1product Knowledge & Skills Gate",
        "port": PORT,
        "skills_count": len(skills),
        "skills": skills,
    }


def get_system_info() -> Dict[str, Any]:
    ports = [{"port": p, "label": lbl, "open": probe_port(p)} for p, lbl in WATCHED_PORTS]
    return {
        "service": "outbox1product Sovereign Router & Knowledge Gate",
        "version": "v1.0.0-OUTBOX1-GATE-7782",
        "port": PORT,
        "blank_persona_default": True,
        "host": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "hostname": platform.node(),
        },
        "ports": ports,
        "open_ports": [p for p in ports if p["open"]],
        "knowledge": {
            "docs_indexed": len(STORE.docs),
            "terms_indexed": len(STORE.postings),
        },
        "discovery": STORE.discovery,
        "hook": build_serial_and_sha("info"),
        "endpoints": [
            f"GET  http://127.0.0.1:{PORT}/",
            f"GET  http://127.0.0.1:{PORT}/health",
            f"GET  http://127.0.0.1:{PORT}/v1/discover",
            f"GET  http://127.0.0.1:{PORT}/v1/knowledge?q=<query>",
            f"POST http://127.0.0.1:{PORT}/v1/knowledge/query",
            f"GET  http://127.0.0.1:{PORT}/v1/skills",
            f"GET  http://127.0.0.1:{PORT}/v1/info",
            f"GET  http://127.0.0.1:{PORT}/v1/reports?type=summary&format=json|md",
            f"POST http://127.0.0.1:{PORT}/v1/route",
            f"POST http://127.0.0.1:{PORT}/v1/reports/speak",
        ],
    }


def build_report(report_type: str = "summary", fmt: str = "json", query: str = "") -> Dict[str, Any]:
    info = get_system_info()
    open_labels = [f"{p['port']} ({p['label']})" for p in info["open_ports"]]
    closed_labels = [f"{p['port']} ({p['label']})" for p in info["ports"] if not p["open"]]
    disc = info["discovery"]
    resolved = disc["resolved"]
    matches = STORE.query(query, limit=4) if query else []

    apex = {
        "priority": "P1_TOP_APEX",
        "status": "READY",
        "serial": info["hook"]["serialTag"],
        "sha": info["hook"]["shaShort"],
        "persona_mode": "BLANK_EMPTY_DEFAULT (LLM unforced)",
        "open_ports": open_labels,
        "docs_indexed": len(STORE.docs),
        "portals_discovered": disc["portal_count"],
    }
    tier2 = {
        "priority": "P2_ACCESS_AND_PATHS",
        "resolved_paths": resolved,
        "closed_ports": closed_labels,
        "ambient_voice_7780": probe_port(7780),
        "local_brain_7777": probe_port(7777),
        "express_server_3000": probe_port(3000),
    }
    tier3 = {
        "priority": "P3_KNOWLEDGE_OR_DETAILS",
        "report_type": report_type,
        "indexed_sources": [{"id": d["id"], "title": d["title"], "category": d["category"], "bytes": d["bytes"]} for d in STORE.docs.values()],
        "query_matches": matches,
    }

    md_lines = [
        f"# [P1 TOP APEX] Outbox1 Gate :{PORT} — {apex['serial']} {apex['sha']}",
        f"- **Persona Mode:** {apex['persona_mode']}",
        f"- **Open Ports:** {', '.join(open_labels) if open_labels else 'None'}",
        f"- **Indexed Knowledge:** {apex['docs_indexed']} docs / {len(STORE.postings)} terms · Portals: {apex['portals_discovered']}",
        "",
        "## [P2 ACCESS & AUTO-DISCOVERY]",
        *[f"- **{k}:** `{v}`" for k, v in resolved.items() if v],
        "",
        "## [P3 KNOWLEDGE SOURCES]",
        *[f"- `{d['title']}` ({d['category']}, {d['bytes']} B)" for d in STORE.docs.values()],
    ]
    if matches:
        md_lines.extend(["", "## [QUERY MATCHES]", *[f"- **{m['title']}** (score {m['score']}): {m['excerpt'][:260]}" for m in matches]])

    md_text = "\n".join(md_lines)
    voice_summary = (
        f"بوابة المعرفة outbox1 على المنفذ {PORT} جاهزة بوضع البرسونا الفارغة. "
        f"المنافذ المفتوحة: {', '.join(open_labels) if open_labels else 'البوابة 7782 فقط'}. "
        f"تم فهرسة {len(STORE.docs)} وثيقة معرفية واكتشاف {disc['portal_count']} بوابة تلقائياً."
    )

    return {
        "report_type": report_type,
        "format": fmt,
        "apex": apex,
        "tier2": tier2,
        "tier3": tier3,
        "markdown": md_text,
        "voice_summary": voice_summary,
    }


def route_blank_persona_request(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Route a message to LLM (:7777 or :3000/api/chat) WITHOUT injecting any forced persona.
    Falls back to database retrieval if LLMs are offline."""
    user_msg = str(payload.get("message") or payload.get("prompt") or "").strip()
    if not user_msg:
        return {"ok": False, "error": "empty_message"}

    # Explicitly preserve blank persona unless caller intentionally supplies system_prompt
    explicit_system = str(payload.get("system_prompt") or payload.get("systemPrompt") or "").strip()
    include_db = bool(payload.get("include_db", True))
    db_matches = STORE.query(user_msg, limit=3) if include_db else []

    final_user_content = user_msg
    if db_matches:
        db_context = "\n\n".join([f"[{m['title']} | {m['source']}]\n{m['excerpt']}" for m in db_matches])
        final_user_content = f"{user_msg}\n\n[Database Context]:\n{db_context}"

    messages: List[Dict[str, str]] = []
    if explicit_system:
        messages.append({"role": "system", "content": explicit_system})
    messages.append({"role": "user", "content": final_user_content})

    target = str(payload.get("target") or "auto").lower()
    temperature = float(payload.get("temperature", 0.7))
    max_tokens = int(payload.get("max_tokens", 1024))

    # 1. Local :7777 if available
    if target in ("auto", "local") and probe_port(7777):
        body = json.dumps({
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:7777/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                txt = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if txt:
                    return {
                        "ok": True,
                        "routed_via": "local:7777",
                        "persona_used": explicit_system or "BLANK_EMPTY",
                        "reply": txt.strip(),
                        "db_matches": [{"title": m["title"], "score": m["score"]} for m in db_matches],
                    }
        except Exception:
            pass

    # 2. Express /api/chat on :3000 if available
    if target in ("auto", "cloud", "express") and probe_port(3000):
        body = json.dumps({
            "mode": "online",
            "provider": str(payload.get("provider") or "auto"),
            "model": str(payload.get("model") or "auto"),
            "blankPersona": not bool(explicit_system),
            "systemPrompt": explicit_system,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": messages,
        }, ensure_ascii=False).encode("utf-8")
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:3000/api/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=22.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                txt = data.get("reply") or data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if txt:
                    return {
                        "ok": True,
                        "routed_via": f"express:3000/{data.get('provider', 'auto')}",
                        "persona_used": explicit_system or "BLANK_EMPTY",
                        "reply": str(txt).strip(),
                        "db_matches": [{"title": m["title"], "score": m["score"]} for m in db_matches],
                    }
        except Exception:
            pass

    # 3. Pure Database Offline Response (Zero persona)
    if db_matches:
        combined = "\n\n---\n\n".join([f"[{m['title']}]\n{m['excerpt']}" for m in db_matches])
        return {
            "ok": True,
            "routed_via": "database_offline",
            "persona_used": explicit_system or "BLANK_EMPTY",
            "reply": combined,
            "db_matches": [{"title": m["title"], "score": m["score"]} for m in db_matches],
        }

    return {
        "ok": False,
        "routed_via": "offline_no_match",
        "persona_used": explicit_system or "BLANK_EMPTY",
        "reply": "No matching entry found in database and no LLM endpoint (:7777 / :3000) is reachable.",
        "db_matches": [],
    }


class Outbox1GateHandler(BaseHTTPRequestHandler):
    server_version = "Outbox1KnowledgeGate/1.0"

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Cache-Control", "no-store")

    def _send_json(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._cors_headers()
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_text(self, code: int, text: str, content_type: str = "text/plain; charset=utf-8") -> None:
        raw = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self._cors_headers()
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _serve_file(self, file_path: Path, force_type: Optional[str] = None) -> None:
        try:
            data = file_path.read_bytes()
        except OSError as exc:
            self._send_json(404, {"error": f"Unable to read {file_path}: {exc}"})
            return
        ctype = force_type or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "application/javascript"):
            if "charset=" not in ctype:
                ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self._cors_headers()
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="ignore")
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            idx = discover_asset("index.html")
            if idx:
                return self._serve_file(idx, "text/html")
            return self._send_json(404, {"error": "index.html not found in discovered roots"})

        if path == "/health":
            info = get_system_info()
            return self._send_json(200, {
                "ok": True,
                "status": "ONLINE",
                "port": PORT,
                "blank_persona_default": True,
                "docs_indexed": info["knowledge"]["docs_indexed"],
                "terms_indexed": info["knowledge"]["terms_indexed"],
                "open_ports": info["open_ports"],
                "hook": info["hook"],
                "endpoints": info["endpoints"],
            })

        if path == "/v1/discover":
            if qs.get("reload", [""])[0] in ("1", "true"):
                STORE.reload()
            return self._send_json(200, {
                "ok": True,
                "docs_indexed": len(STORE.docs),
                "terms_indexed": len(STORE.postings),
                "discovery": STORE.discovery,
            })

        if path == "/v1/skills":
            return self._send_json(200, get_skills_catalog())

        if path == "/v1/info":
            return self._send_json(200, get_system_info())

        if path == "/v1/knowledge":
            q = qs.get("q", [""])[0].strip()
            limit = int(qs.get("limit", ["5"])[0] or 5)
            if not q:
                return self._send_json(200, {
                    "docs_indexed": len(STORE.docs),
                    "terms_indexed": len(STORE.postings),
                    "sources": [{"id": d["id"], "title": d["title"], "category": d["category"], "source": d["source"], "bytes": d["bytes"]} for d in STORE.docs.values()],
                })
            return self._send_json(200, {"query": q, "results": STORE.query(q, limit=limit)})

        if path == "/v1/reports":
            rtype = qs.get("type", ["summary"])[0]
            fmt = qs.get("format", ["json"])[0].lower()
            q = qs.get("q", [""])[0]
            rep = build_report(report_type=rtype, fmt=fmt, query=q)
            if fmt in ("md", "markdown", "text"):
                return self._send_text(200, rep["markdown"], "text/markdown" if fmt != "text" else "text/plain")
            return self._send_json(200, rep)

        if path == "/v1/reports/speak":
            rtype = qs.get("type", ["summary"])[0]
            lang = qs.get("language", ["mix"])[0]
            rep = build_report(report_type=rtype, fmt="json")
            ambient = forward_ambient_voice(rep["voice_summary"], language=lang)
            return self._send_json(200, {"ok": True, "report": rep["apex"], "voice_text": rep["voice_summary"], "ambient7780": ambient})

        # Static auto-discovered assets & portals
        if path == "/pages.json":
            pj = discover_asset("pages.json", "public/pages.json")
            if pj:
                return self._serve_file(pj, "application/json")
            return self._send_json(404, {"error": "pages.json not found"})

        if path in ("/seVen_theme.css", "/public/seVen_theme.css"):
            css = discover_asset("public/seVen_theme.css", "seVen_theme.css")
            if css:
                return self._serve_file(css, "text/css")
            return self._send_text(404, "/* seVen_theme.css not found */", "text/css")

        if path == "/7772.TXT":
            txt = discover_asset("7772.TXT")
            if txt:
                return self._serve_file(txt, "text/plain")
            return self._send_json(404, {"error": "7772.TXT not found"})

        if path.startswith("/pages/"):
            fname = Path(urllib.parse.unquote(path[len("/pages/"):])).name
            portal = discover_asset(f"pages/{fname}", f"public/pages/{fname}")
            if portal:
                return self._serve_file(portal)
            return self._send_json(404, {"error": f"Portal {fname} not found"})

        if path.endswith(".html"):
            fname = Path(urllib.parse.unquote(path)).name
            html_file = discover_asset(fname, f"pages/{fname}", f"public/pages/{fname}")
            if html_file:
                return self._serve_file(html_file, "text/html")

        return self._send_json(404, {"error": f"Unknown route: {path}", "port": PORT})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/v1/discover/reload":
            reloaded = STORE.reload()
            return self._send_json(200, {"ok": True, **reloaded})

        if path == "/v1/knowledge/query":
            q = str(body.get("query") or body.get("q") or "").strip()
            limit = int(body.get("limit", 5))
            return self._send_json(200, {"query": q, "results": STORE.query(q, limit=limit)})

        if path in ("/v1/reports", "/v1/reports/generate"):
            rtype = str(body.get("type") or "summary")
            fmt = str(body.get("format") or "json").lower()
            q = str(body.get("query") or "")
            rep = build_report(report_type=rtype, fmt=fmt, query=q)
            return self._send_json(200, rep)

        if path == "/v1/reports/speak":
            rtype = str(body.get("type") or "summary")
            lang = body.get("language")
            custom_text = str(body.get("text") or "").strip()
            rep = build_report(report_type=rtype, fmt="json", query=str(body.get("query") or ""))
            spoken = custom_text or rep["voice_summary"]
            ambient = forward_ambient_voice(spoken, language=lang)
            return self._send_json(200, {"ok": True, "report": rep["apex"], "voice_text": spoken, "ambient7780": ambient})

        if path in ("/v1/ambient/speak", "/api/ambient/speak"):
            text = str(body.get("text") or "").strip()
            lang = body.get("language")
            res = forward_ambient_voice(text, language=lang)
            return self._send_json(200 if text else 400, res)

        if path in ("/v1/route", "/v1/chat", "/v1/llm/chat"):
            routed = route_blank_persona_request(body)
            return self._send_json(200 if routed.get("ok") else 503, routed)

        return self._send_json(404, {"error": f"Unknown POST route: {path}"})

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Outbox1GateHandler)
    print(f"[outbox1product] Knowledge/Skills/Info/Reports Gate running on http://127.0.0.1:{PORT}")
    print(f"[outbox1product] Blank Persona Default: ON | Docs Indexed: {len(STORE.docs)} | Portals: {STORE.discovery['portal_count']}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
