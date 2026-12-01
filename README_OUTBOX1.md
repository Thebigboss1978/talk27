# OUTBOX1PRODUCT — BLANK PERSONA INDEX, SERVER & KNOWLEDGE GATE (:7782)
> **Priority P1 Apex Summary:** Standalone main interface (`index.html`), blank-persona Express server (`server.ts`), and zero-dependency Python 3 Knowledge/Skills/Information/Reports Router (`server.py` on port `7782`) with fault-tolerant Auto Path Discovery across `./`, `../seVen_Root_knowledge_Gates`, and `/Users/seVen/seVen_Root_knowledge_Gates`.

---

## 01. FRONT PIPELINE LOGIC (HOW `outbox1product/index.html` WORKS)

```text
[User Prompt / File / Query]
        │
        ▼
[1. Blank Persona Check] ──► Default = `Blank` (systemPrompt = "", zero forced persona injected to LLM)
        │
        ▼
[2. Auto Path Discovery] ──► Searches ./ | ../seVen_Root_knowledge_Gates | /Users/seVen/seVen_Root_knowledge_Gates | :7782
        │                    (Never halts if launched from another directory or path)
        ▼
[3. Knowledge & Routing] ──► Offline DB (`seVenDB` + `7772.TXT` + Inverted Index)
        │                    OR Direct LLM (`:7777` Local SSE / `/api/chat` Cloud `.env`)
        │                    OR Knowledge Gate (`http://127.0.0.1:7782/v1/*`)
        ▼
[4. Output & Ambient]    ──► Clean UI Reply + Optional Voice Dispatch (`http://127.0.0.1:7780/v1/ambient/speak`)
```

---

## 02. LAUNCH COMMANDS (PYTHON `:7782` & EXPRESS `:3000`)

```bash
# A) Start Python Knowledge, Skills, Info & Reports Service + Main Router (Port 7782)
python3 outbox1product/server.py

# B) Or start Express Blank-Persona Server directly (Port 3000)
npx tsx outbox1product/server.ts

# C) Or open directly offline via Chrome file://
# file:///Users/seVen/seVen_Root_knowledge_Gates/index.html  (or outbox1product/index.html)
```

---

## 03. KNOWLEDGE GATE `:7782` SERVICE COMMANDS (`curl`)

```bash
# 1. Health & Open Ports Telemetry
curl -sS http://127.0.0.1:7782/health

# 2. Full Auto-Discovery Path Map (never crashes on moved paths)
curl -sS http://127.0.0.1:7782/v1/discover

# 3. Skills Catalog as a Service
curl -sS http://127.0.0.1:7782/v1/skills

# 4. System Info & Endpoints Directory
curl -sS http://127.0.0.1:7782/v1/info

# 5. Knowledge Search (Inverted Keyword + Arabic Prefix Index)
curl -sS "http://127.0.0.1:7782/v1/knowledge?q=777"
curl -sS -X POST http://127.0.0.1:7782/v1/knowledge/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"seVenDB","limit":4}'

# 6. Top-Down Pyramidal Report (JSON or Markdown)
curl -sS "http://127.0.0.1:7782/v1/reports?type=summary&format=json"
curl -sS "http://127.0.0.1:7782/v1/reports?type=summary&format=md"

# 7. Speak Report via Ambient Voice (:7780)
curl -sS -X POST http://127.0.0.1:7782/v1/reports/speak \
  -H 'Content-Type: application/json' \
  -d '{"type":"summary","language":"mix"}'

# 8. Blank-Persona LLM + Database Router (Zero forced persona)
curl -sS -X POST http://127.0.0.1:7782/v1/route \
  -H 'Content-Type: application/json' \
  -d '{"message":"Summarize available ports and portals cleanly","include_db":true}'
```
