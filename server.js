const http = require('http');
const fs = require('fs');
const path = require('path');

const geminiKeyPool = [];
function cleanEnvVal(raw) {
  let val = String(raw || '').trim();
  if (val.length >= 2 && (val[0] === '"' || val[0] === "'") && val[0] === val[val.length - 1]) {
    return val.slice(1, -1).trim();
  }
  val = val.replace(/\s+#.*$/, '').trim();
  if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
    val = val.slice(1, -1).trim();
  }
  return val;
}

// Automatically load environment files from known sovereign paths without nagging
function loadSovereignEnv() {
  const os = require('os');
  for (const k of ['GEMINI_API_KEY', 'GOOGLE_API_KEY']) {
    const ev = String(process.env[k] || '').trim();
    if (ev && !/^MY_/i.test(ev) && !geminiKeyPool.includes(ev)) geminiKeyPool.push(ev);
  }
  const envPaths = [
    path.join(process.cwd(), '.env'),
    path.join(__dirname, '.env'),
    '/Users/seVen/.env',
    path.join(os.homedir(), '.env'),
    '/Users/macos/.env',
    path.join(__dirname, '..', '.env')
  ];
  const seenReal = new Set();

  for (const envPath of envPaths) {
    try {
      if (!fs.existsSync(envPath)) continue;
      const realPath = fs.realpathSync(envPath);
      if (seenReal.has(realPath)) continue;
      seenReal.add(realPath);
      const content = fs.readFileSync(realPath, 'utf8');
      const lines = content.split('\n');
      for (const line of lines) {
        let trimmed = line.trim();
        if (!trimmed || trimmed.startsWith('#')) continue;
        if (/^export\s+/i.test(trimmed)) trimmed = trimmed.replace(/^export\s+/i, '').trim();
        const eqIdx = trimmed.indexOf('=');
        if (eqIdx > 0) {
          const key = trimmed.slice(0, eqIdx).trim();
          const val = cleanEnvVal(trimmed.slice(eqIdx + 1));
          if (val && !/^MY_/i.test(val)) {
            if ((key === 'GEMINI_API_KEY' || key === 'GOOGLE_API_KEY') && !geminiKeyPool.includes(val)) {
              geminiKeyPool.push(val);
            }
            if (!process.env[key] || /^MY_/i.test(process.env[key])) {
              process.env[key] = val;
            }
          }
        }
      }
      console.log(`[seVeN ENV] Loaded environment configuration from: ${realPath}`);
    } catch (_) {}
  }
}
loadSovereignEnv();

const geminiModelCache = { models: [], fetchedAt: 0, lastWorking: null, keyHash: '' };
const EXCLUDED_MODEL_TOKENS = [
  '1.5', '2.0', 'gemini-pro', 'imagen', 'veo', 'lyria', 'tts',
  'live', 'transcribe', 'audio', 'image', 'aqa', 'robotics',
  'computer-use', 'deep-research', 'nano-banana', 'genie', 'embedding',
  'gemma-2', 'learnlm'
];

const isRealEnvKey = (v) => Boolean(v && !String(v).startsWith('MY_') && String(v).trim().length > 4);
const isProviderKeyValid = (pid, v) => {
  if (!isRealEnvKey(v)) return false;
  const s = String(v).trim();
  if (pid === 'google' || pid === 'google_openai') return true;
  if (s.startsWith('AIza')) return false;
  if (pid === 'groq' && !s.startsWith('gsk_')) return false;
  return true;
};

const OPENAI_PROVIDERS = {
  openai:        { label: 'OpenAI',       baseUrl: 'https://api.openai.com/v1',          envKey: 'OPENAI_API_KEY',     defaultModel: 'auto' },
  openrouter:    { label: 'OpenRouter',   baseUrl: 'https://openrouter.ai/api/v1',       envKey: 'OPENROUTER_API_KEY', defaultModel: 'auto' },
  groq:          { label: 'Groq',         baseUrl: 'https://api.groq.com/openai/v1',     envKey: 'GROQ_API_KEY',       defaultModel: 'auto' },
  deepseek:      { label: 'DeepSeek',     baseUrl: 'https://api.deepseek.com/v1',        envKey: 'DEEPSEEK_API_KEY',   defaultModel: 'auto' },
  mistral:       { label: 'Mistral',      baseUrl: 'https://api.mistral.ai/v1',          envKey: 'MISTRAL_API_KEY',    defaultModel: 'auto' },
  together:      { label: 'Together AI',  baseUrl: 'https://api.together.xyz/v1',        envKey: 'TOGETHER_API_KEY',   defaultModel: 'auto' },
  xai:           { label: 'xAI (Grok)',   baseUrl: 'https://api.x.ai/v1',                envKey: 'XAI_API_KEY',        defaultModel: 'auto' },
  google_openai: { label: 'Google (OpenAI API)', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai', envKey: 'GEMINI_API_KEY', defaultModel: 'auto' },
  ollama:        { label: 'Ollama',       baseUrl: process.env.OLLAMA_BASE_URL || 'http://127.0.0.1:11434/v1', envKey: '', defaultModel: 'auto' },
  lmstudio:      { label: 'LM Studio',    baseUrl: 'http://127.0.0.1:1234/v1',           envKey: '',                   defaultModel: 'auto' },
  local7777:     { label: 'Local 7777',   baseUrl: 'http://127.0.0.1:7777/v1',           envKey: '',                   defaultModel: 'auto' },
  custom:        { label: 'Custom OpenAI', baseUrl: process.env.OPENAI_BASE_URL || '',   envKey: 'OPENAI_API_KEY',     defaultModel: process.env.OPENAI_MODEL || 'auto' }
};

function requestJsonUrl(targetUrl, method = 'GET', headers = {}, bodyStr = null, timeoutMs = 25000) {
  return new Promise((resolve) => {
    try {
      const u = new URL(targetUrl);
      const lib = u.protocol === 'https:' ? require('https') : http;
      const reqHeaders = { 'User-Agent': 'aistudio-build', ...headers };
      if (bodyStr !== null) reqHeaders['Content-Length'] = Buffer.byteLength(bodyStr);
      const req = lib.request(u, { method, headers: reqHeaders, timeout: timeoutMs }, (res) => {
        let buf = '';
        res.on('data', (c) => { buf += c; });
        res.on('end', () => {
          let parsed = null;
          try { parsed = JSON.parse(buf); } catch (_) {}
          resolve({ status: res.statusCode || 0, data: parsed, raw: buf });
        });
      });
      req.on('error', (e) => resolve({ status: 0, error: e.message }));
      req.on('timeout', () => { try { req.destroy(); } catch (_) {} resolve({ status: 0, error: 'timeout' }); });
      if (bodyStr !== null) req.write(bodyStr);
      req.end();
    } catch (e) {
      resolve({ status: 0, error: e.message });
    }
  });
}

async function discoverOpenAIModels(baseUrl, apiKey = '') {
  try {
    const cleanBase = baseUrl.replace(/\/chat\/completions\/?$/, '').replace(/\/+$/, '');
    const modelsUrl = cleanBase.endsWith('/v1') || cleanBase.includes('/v1beta/') ? `${cleanBase}/models` : `${cleanBase}/v1/models`;
    const headers = isRealEnvKey(apiKey) ? { Authorization: `Bearer ${apiKey}` } : {};
    const out = await requestJsonUrl(modelsUrl, 'GET', headers, null, 4500);
    if (out.status === 401 || out.status === 403) {
      return { models: [], error: out.data?.error?.message || `HTTP ${out.status}` };
    }
    const list = Array.isArray(out?.data?.data) ? out.data.data : (Array.isArray(out?.data?.models) ? out.data.models : []);
    if (list.length > 0) {
      const skip = /embed|whisper|tts|dall-e|moderation|realtime|audio|image|sora|babbage|davinci|instruct|transcribe|search|codex|guard|vision-only/i;
      const rank = (id) => {
        const s = id.toLowerCase();
        if (s.endsWith('/auto') || s === 'auto') return 0;
        if (s.includes('latest') || s.endsWith('-chat')) return 1;
        if (s.includes('flash') || s.includes('mini') || s.includes('small') || s.includes('instant')) return 2;
        return 3;
      };
      const chatIds = list
        .map((x) => String(x.id || x.name || '').trim())
        .filter((id) => id && !skip.test(id))
        .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      return { models: chatIds.length ? chatIds.slice(0, 5) : [String(list[0].id || list[0].name || '')].filter(Boolean), error: '' };
    }
  } catch (_) {}
  return { models: [], error: '' };
}

async function discoverOpenAIModel(baseUrl, apiKey = '') {
  const res = await discoverOpenAIModels(baseUrl, apiKey);
  return res.models[0] || '';
}

async function callOpenAICompatible({ provider = 'custom', endpoint = '', model = 'auto', messages = [], systemPrompt = '' }) {
  const cfg = OPENAI_PROVIDERS[provider] || OPENAI_PROVIDERS.custom;
  let targetBase = (endpoint || cfg.baseUrl || '').trim();
  if (!targetBase) return { error: `عنوان المزود (${provider}) غير مضبوط في الخادم أو الواجهة.` };

  let parsedUrl;
  try { parsedUrl = new URL(targetBase); } catch (_) { return { error: 'رابط نقطة النهاية غير صالح.' }; }
  if (parsedUrl.protocol !== 'http:' && parsedUrl.protocol !== 'https:') {
    return { error: 'يُسمح فقط ببروتوكول HTTP/HTTPS.' };
  }

  const chatUrl = targetBase.endsWith('/chat/completions')
    ? targetBase
    : `${targetBase.replace(/\/+$/, '')}/chat/completions`;

  const envKeyName = cfg.envKey || 'OPENAI_API_KEY';
  const apiKey = envKeyName ? (process.env[envKeyName] || (envKeyName === 'GEMINI_API_KEY' ? process.env.GOOGLE_API_KEY : '') || '') : '';
  if (envKeyName && !isRealEnvKey(apiKey)) {
    return { error: `مفتاح ${envKeyName} غير مضبوط في متغيرات البيئة على الخادم.` };
  }

  let candidates = [];
  if (model && model !== 'auto') {
    candidates = [model];
  } else if (cfg.defaultModel && cfg.defaultModel !== 'auto') {
    candidates = [cfg.defaultModel];
  } else if (provider === 'google_openai') {
    const gDisc = await discoverGeminiModels(apiKey);
    if (gDisc.error) return { error: `${cfg.label}: ${gDisc.error}` };
    candidates = gDisc.models;
  } else {
    const oDisc = await discoverOpenAIModels(targetBase, apiKey);
    if (oDisc.error) return { error: `${cfg.label}: ${oDisc.error}` };
    candidates = oDisc.models.length ? oDisc.models : ['auto'];
  }

  const fwdMessages = Array.isArray(messages) && messages.length > 0
    ? messages
    : (systemPrompt ? [{ role: 'system', content: systemPrompt }, { role: 'user', content: '' }] : [{ role: 'user', content: '' }]);

  const headers = { 'Content-Type': 'application/json' };
  if (isRealEnvKey(apiKey)) headers.Authorization = `Bearer ${apiKey}`;

  let lastErr = '';
  for (const chosenModel of candidates) {
    const payloadObj = { messages: fwdMessages, temperature: 0.7, max_tokens: 1024 };
    if (chosenModel && chosenModel !== 'default' && chosenModel !== 'auto') payloadObj.model = chosenModel;

    const res = await requestJsonUrl(chatUrl, 'POST', headers, JSON.stringify(payloadObj), 20000);
    if (res.error) { lastErr = res.error; continue; }
    const msg = res.data?.choices?.[0]?.message;
    const reply = msg?.content || msg?.reasoning_content || res.data?.reply || '';
    if (res.status >= 200 && res.status < 300 && reply) {
      return {
        text: reply,
        reasoning: (msg?.content && msg?.reasoning_content) ? msg.reasoning_content : null,
        model: res.data?.model || chosenModel || cfg.label,
        provider: cfg.label
      };
    }
    lastErr = res.data?.error?.message || (typeof res.data?.error === 'string' ? res.data.error : '') || res.raw?.slice(0, 180) || `HTTP ${res.status}`;
    if (res.status === 401 || res.status === 403) break;
  }
  return { error: `${cfg.label}: ${lastErr || 'تعذر الاتصال'}` };
}

async function discoverGeminiModels(apiKey) {
  const now = Date.now();
  const keySig = String(apiKey || '').slice(-6);
  if (!geminiModelCache.models.length || geminiModelCache.keyHash !== keySig || (now - geminiModelCache.fetchedAt > 300000)) {
    const out = await requestJsonUrl(
      `https://generativelanguage.googleapis.com/v1beta/models?key=${encodeURIComponent(apiKey)}`,
      'GET',
      {},
      null,
      5000
    );
    if (out.status === 400 || out.status === 401 || out.status === 403) {
      return { models: [], error: out.data?.error?.message || `HTTP ${out.status}` };
    }
    const rawList = out?.data;
    if (rawList && Array.isArray(rawList.models)) {
      const rank = (name) => {
        const ml = name.toLowerCase();
        if (ml === 'gemini-flash-latest') return 0;
        if (ml === 'gemini-flash-lite-latest') return 1;
        if (ml === 'gemini-4-hydrogen') return 2;
        if (ml.includes('flash-lite') || ml.includes('flash')) return 3;
        if (ml.includes('hydrogen')) return 4;
        if (ml.includes('pro') || ml.includes('neon') || ml.includes('carbon') || ml.includes('argon')) return 5;
        return 4;
      };
      const filtered = rawList.models
        .filter((item) => Array.isArray(item.supportedGenerationMethods) && item.supportedGenerationMethods.includes('generateContent'))
        .map((item) => String(item.name || '').replace(/^models\//, '').trim())
        .filter((name) => name && !EXCLUDED_MODEL_TOKENS.some((tok) => name.toLowerCase().includes(tok)))
        .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      if (filtered.length > 0) {
        geminiModelCache.models = filtered;
        geminiModelCache.fetchedAt = now;
        geminiModelCache.keyHash = keySig;
      }
    }
  }

  const ordered = [];
  if (geminiModelCache.lastWorking && geminiModelCache.keyHash === keySig) ordered.push(geminiModelCache.lastWorking);
  for (const m of geminiModelCache.models) if (!ordered.includes(m)) ordered.push(m);
  if (!ordered.length) ordered.push('gemini-4-hydrogen');
  return { models: ordered.slice(0, 6), error: '' };
}

const PORT = parseInt(process.env.PORT || '3000', 10);
const HOST = '0.0.0.0';

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.ogg': 'audio/ogg',
  '.txt': 'text/plain; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
};

// In-Memory WebRTC One-Touch Signaling Registry
const signalPeers = new Map(); // id -> { id, name, status, lastSeen, messages: [] }
const signalSseClients = new Map(); // id -> res

// Room-Isolated Sovereign Sessions for Direct P2P Calling (Each wave/room has its own isolated space)
const p2pRooms = new Map();

function getOrCreateP2pRoom(roomId) {
  const key = String(roomId || 'default').trim() || 'default';
  if (!p2pRooms.has(key)) {
    p2pRooms.set(key, {
      roomId: key,
      devices: new Map(),
      callId: null,
      caller: null,
      target: null,
      callState: 'idle', // 'idle' | 'calling' | 'connected'
      offer: null,
      answer: null,
      candidates: [],
      lastActivity: Date.now()
    });
  }
  return p2pRooms.get(key);
}

// Cleanup inactive rooms (> 20 mins)
setInterval(() => {
  const now = Date.now();
  for (const [id, room] of p2pRooms.entries()) {
    if (now - room.lastActivity > 20 * 60 * 1000) {
      p2pRooms.delete(id);
    }
  }
}, 30000);

// Dedicated Two-Party Sovereign Session for Direct P2P Calling (legacy default fallback)
const p2pSession = getOrCreateP2pRoom('default');

// Periodic cleanup of offline peers (inactive > 45s)
setInterval(() => {
  const now = Date.now();
  for (const [id, peer] of signalPeers.entries()) {
    if (now - peer.lastSeen > 45000) {
      signalPeers.delete(id);
      const client = signalSseClients.get(id);
      if (client) {
        try { client.end(); } catch (_) {}
        signalSseClients.delete(id);
      }
    }
  }
}, 10000);

const server = http.createServer((req, res) => {
  // CORS & Security headers
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', '*');

  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    res.end();
    return;
  }

  // Health check endpoint
  if (req.url === '/health' || req.url === '/ping') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ status: 'ok', uptime: process.uptime() }));
    return;
  }

  // --- WebRTC Direct One-Touch Signaling Hub (/api/signal/*) ---
  if (req.url.startsWith('/api/signal')) {
    const parsedUrl = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    const pathname = parsedUrl.pathname;

    // --- Dedicated Universal Direct Calling Engine (No roles, pure Call & Answer, isolated by room/wave) ---
    if (pathname === '/api/signal/p2p_session' && req.method === 'GET') {
      const roomId = parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
      const session = getOrCreateP2pRoom(roomId);
      const deviceId = parsedUrl.searchParams.get('device_id') || 'dev_' + req.socket.remoteAddress;
      if (!session.devices) session.devices = new Map();
      session.devices.set(deviceId, Date.now());

      const now = Date.now();
      let otherConnected = false;
      for (const [id, seen] of session.devices.entries()) {
        if (id !== deviceId && (now - seen < 18000)) {
          otherConnected = true;
          break;
        }
      }

      // Auto-reset stale call if abandoned for > 45s
      if (session.callState !== 'idle' && (Date.now() - session.lastActivity > 45000)) {
        session.callState = 'idle';
        session.offer = null;
        session.answer = null;
        session.caller = null;
      }

      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        roomId: session.roomId,
        callId: session.callId,
        caller: session.caller,
        callState: session.callState,
        offer: session.offer,
        answer: session.answer,
        otherOnline: otherConnected
      }));
      return;
    }

    if (pathname === '/api/signal/p2p_call' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const data = JSON.parse(body || '{}');
          const roomId = data.room || data.wave || parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
          const session = getOrCreateP2pRoom(roomId);
          session.callId = Date.now();
          session.caller = data.caller || 'device_caller';
          session.offer = data.offer;
          session.answer = null;
          session.callState = 'calling';
          session.lastActivity = Date.now();
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true, callId: session.callId, room: roomId }));
        } catch (err) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: err.message }));
        }
      });
      return;
    }

    if (pathname === '/api/signal/p2p_answer' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const data = JSON.parse(body || '{}');
          const roomId = data.room || data.wave || parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
          const session = getOrCreateP2pRoom(roomId);
          session.answer = data.answer;
          session.callState = 'connected';
          session.lastActivity = Date.now();
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true, room: roomId }));
        } catch (err) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: err.message }));
        }
      });
      return;
    }

    if (pathname === '/api/signal/p2p_hangup' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const data = body ? JSON.parse(body || '{}') : {};
          const roomId = data.room || data.wave || parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
          const session = getOrCreateP2pRoom(roomId);
          session.callState = 'idle';
          session.offer = null;
          session.answer = null;
          session.caller = null;
          session.lastActivity = Date.now();
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true }));
        } catch (_) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true }));
        }
      });
      return;
    }

    if (pathname === '/api/signal/p2p_candidate' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const data = JSON.parse(body || '{}');
          const roomId = data.room || data.wave || parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
          const session = getOrCreateP2pRoom(roomId);
          if (data.candidate) {
            session.candidates.push({ from: data.from, candidate: data.candidate, ts: Date.now() });
            if (session.candidates.length > 60) session.candidates.shift();
          }
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true }));
        } catch (_) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'invalid candidate' }));
        }
      });
      return;
    }

    if (pathname === '/api/signal/p2p_candidates' && req.method === 'GET') {
      const roomId = parsedUrl.searchParams.get('room') || parsedUrl.searchParams.get('wave') || 'default';
      const session = getOrCreateP2pRoom(roomId);
      const role = parsedUrl.searchParams.get('role');
      const other = role === 'party1' ? 'party2' : 'party1';
      const cands = session.candidates.filter(c => c.from === other).map(c => c.candidate);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ candidates: cands }));
      return;
    }

    // 1. SSE Stream for Real-time Instant Signaling Events
    if (pathname === '/api/signal/events') {
      const peerId = parsedUrl.searchParams.get('peer_id');
      const peerName = decodeURIComponent(parsedUrl.searchParams.get('name') || 'مستخدم');
      if (!peerId) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'peer_id required' }));
        return;
      }

      res.writeHead(200, {
        'Content-Type': 'text/event-stream; charset=utf-8',
        'Cache-Control': 'no-cache, no-transform',
        'Connection': 'keep-alive',
        'Access-Control-Allow-Origin': '*'
      });
      res.write(`data: ${JSON.stringify({ type: 'connected', peer_id: peerId })}\n\n`);

      const peer = signalPeers.get(peerId) || { id: peerId, name: peerName, status: 'available', messages: [] };
      peer.name = peerName;
      peer.lastSeen = Date.now();
      signalPeers.set(peerId, peer);
      signalSseClients.set(peerId, res);

      // Flush any queued messages
      if (peer.messages && peer.messages.length > 0) {
        for (const msg of peer.messages) {
          res.write(`data: ${JSON.stringify(msg)}\n\n`);
        }
        peer.messages = [];
      }

      // Heartbeat ping interval
      const pingTimer = setInterval(() => {
        try {
          res.write(': ping\n\n');
          if (signalPeers.has(peerId)) {
            signalPeers.get(peerId).lastSeen = Date.now();
          }
        } catch (_) {
          clearInterval(pingTimer);
        }
      }, 12000);

      req.on('close', () => {
        clearInterval(pingTimer);
        signalSseClients.delete(peerId);
      });
      return;
    }

    // 2. Register or update peer presence
    if (pathname === '/api/signal/register' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const data = JSON.parse(body || '{}');
          if (data.id) {
            const peer = signalPeers.get(data.id) || { id: data.id, messages: [] };
            peer.name = data.name || peer.name || 'مستخدم';
            peer.status = data.status || peer.status || 'available';
            peer.lastSeen = Date.now();
            signalPeers.set(data.id, peer);
            res.writeHead(200, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ success: true, peer }));
            return;
          }
        } catch (_) {}
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid payload' }));
      });
      return;
    }

    // 2.5 Real-Time Pair Status (Check if both Party 1 and Party 2 are online)
    if (pathname === '/api/signal/pair_status' && req.method === 'GET') {
      const now = Date.now();
      const p1 = signalPeers.get('party1');
      const p2 = signalPeers.get('party2');
      const p1Online = !!(p1 && (now - p1.lastSeen < 18000));
      const p2Online = !!(p2 && (now - p2.lastSeen < 18000));
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        party1: { online: p1Online, name: p1 ? p1.name : 'الطرف الأول' },
        party2: { online: p2Online, name: p2 ? p2.name : 'الطرف الثاني' },
        both_online: p1Online && p2Online
      }));
      return;
    }

    // 3. List active online peers
    if (pathname === '/api/signal/peers' && req.method === 'GET') {
      const exclude = parsedUrl.searchParams.get('exclude');
      const now = Date.now();
      const activePeers = [];
      for (const [id, p] of signalPeers.entries()) {
        if (id !== exclude && (now - p.lastSeen < 35000)) {
          activePeers.push({ id: p.id, name: p.name, status: p.status, lastSeen: p.lastSeen });
        }
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ peers: activePeers }));
      return;
    }

    // 4. Send signal message (call, offer, answer, ice, hangup)
    if (pathname === '/api/signal/send' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const msg = JSON.parse(body || '{}');
          if (msg.to && msg.from) {
            const destPeer = signalPeers.get(msg.to);
            const clientRes = signalSseClients.get(msg.to);
            let delivered = false;

            if (clientRes) {
              try {
                clientRes.write(`data: ${JSON.stringify(msg)}\n\n`);
                delivered = true;
              } catch (_) {
                signalSseClients.delete(msg.to);
              }
            }

            if (destPeer) {
              if (!destPeer.messages) destPeer.messages = [];
              destPeer.messages.push(msg);
              if (destPeer.messages.length > 50) destPeer.messages.shift();
            }

            res.writeHead(200, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ success: true, delivered }));
            return;
          }
        } catch (_) {}
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid message' }));
      });
      return;
    }

    // 5. Fallback polling for queued messages
    if (pathname === '/api/signal/poll' && req.method === 'GET') {
      const peerId = parsedUrl.searchParams.get('peer_id');
      if (peerId && signalPeers.has(peerId)) {
        const p = signalPeers.get(peerId);
        p.lastSeen = Date.now();
        const queued = p.messages ? p.messages.splice(0) : [];
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ messages: queued }));
        return;
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ messages: [] }));
      return;
    }

    // 6. Leave / Unregister
    if (pathname === '/api/signal/leave' && req.method === 'POST') {
      let body = '';
      req.on('data', chunk => { body += chunk; });
      req.on('end', () => {
        try {
          const d = JSON.parse(body || '{}');
          if (d.id) {
            signalPeers.delete(d.id);
            const client = signalSseClients.get(d.id);
            if (client) {
              try { client.end(); } catch (_) {}
              signalSseClients.delete(d.id);
            }
          }
        } catch (_) {}
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ success: true }));
      });
      return;
    }
  }

  // 1. TCP Socket Port Probe API (/api/probe?ports=22,88,445,5001,7777,... or /api/probe?port=7772 or /api/probe/7772)
  if (req.url.startsWith('/api/probe')) {
    const parsedUrl = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    const portsParam = parsedUrl.searchParams.get('ports') || parsedUrl.searchParams.get('port') || '';
    let portList = portsParam.split(',').map(p => parseInt(p.trim(), 10)).filter(p => !isNaN(p) && p > 0 && p <= 65535);

    // Also support /api/probe/7772 path parameter style
    if (portList.length === 0) {
      const parts = parsedUrl.pathname.split('/').filter(Boolean);
      if (parts.length > 2) {
        const last = parseInt(parts[parts.length - 1], 10);
        if (!isNaN(last) && last > 0 && last <= 65535) portList = [last];
      }
    }
    if (portList.length === 0) {
      portList = [7777, 8000, 5001, 7772, 8080];
    }

    const net = require('net');
    const probeSinglePort = (port) => {
      return new Promise((resolve) => {
        const start = Date.now();
        const socket = new net.Socket();
        let isDone = false;

        socket.setTimeout(800);

        socket.on('connect', () => {
          if (isDone) return;
          isDone = true;
          const latency = Date.now() - start;
          socket.destroy();
          resolve({ port, alive: true, latency_ms: latency, banner: 'OPEN_TCP' });
        });

        socket.on('timeout', () => {
          if (isDone) return;
          isDone = true;
          socket.destroy();
          resolve({ port, alive: false, latency_ms: 0, banner: null });
        });

        socket.on('error', () => {
          if (isDone) return;
          isDone = true;
          socket.destroy();
          resolve({ port, alive: false, latency_ms: 0, banner: null });
        });

        socket.connect(port, '127.0.0.1');
      });
    };

    Promise.all(portList.map(probeSinglePort)).then(results => {
      res.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({
        timestamp: new Date().toISOString(),
        total_scanned: results.length,
        alive_count: results.filter(r => r.alive).length,
        results
      }));
    }).catch(err => {
      res.writeHead(500, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({ error: err.message }));
    });
    return;
  }

  // 1.5 Unified Kernel & Engine Telemetry API (/api/telemetry & /api/status) - "الزبدة كذا جاهزة"
  if (req.url === '/api/telemetry' || req.url === '/api/status') {
    const os = require('os');
    const net = require('net');
    const essentialPorts = [7777, 8000, 5001, 7772, 8080, 11434, 7682, 17493];

    const probePortFast = (port) => {
      return new Promise((resolve) => {
        const start = Date.now();
        const socket = new net.Socket();
        let done = false;
        socket.setTimeout(350);
        socket.on('connect', () => {
          if (done) return;
          done = true;
          const lat = Date.now() - start;
          socket.destroy();
          resolve({ port, alive: true, latency_ms: lat });
        });
        const onFail = () => {
          if (done) return;
          done = true;
          socket.destroy();
          resolve({ port, alive: false, latency_ms: 0 });
        };
        socket.on('timeout', onFail);
        socket.on('error', onFail);
        socket.connect(port, '127.0.0.1');
      });
    };

    Promise.all(essentialPorts.map(probePortFast)).then(gateResults => {
      const brainGate = gateResults.find(g => g.port === 7777);
      const totalMem = os.totalmem();
      const freeMem = os.freemem();
      const usedMem = totalMem - freeMem;
      const memFreePercent = Math.round((freeMem / totalMem) * 100);

      const geminiKey = process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY || '';
      const hasGeminiKey = isRealEnvKey(geminiKey);

      res.writeHead(200, {
        'Content-Type': 'application/json; charset=utf-8',
        'Access-Control-Allow-Origin': '*'
      });
      res.end(JSON.stringify({
        status: 'ok',
        engine: 'seVen Sovereign Kernel',
        uptime_sec: Math.round(process.uptime()),
        timestamp: new Date().toISOString(),
        brain: {
          port: 7777,
          alive: brainGate ? brainGate.alive : false,
          latency_ms: brainGate ? brainGate.latency_ms : 0,
          model: 'Local OpenAI-Compatible (:7777 auto)'
        },
        cloud: {
          available: hasGeminiKey,
          model: geminiModelCache.lastWorking || 'Google Standard (auto)',
          provider: 'Google Standard + OpenAI-Compatible'
        },
        memory: {
          total_gb: +(totalMem / (1024 ** 3)).toFixed(1),
          used_gb: +(usedMem / (1024 ** 3)).toFixed(1),
          free_gb: +(freeMem / (1024 ** 3)).toFixed(1),
          free_pct: memFreePercent
        },
        load_avg: os.loadavg(),
        active_gates_count: gateResults.filter(g => g.alive).length,
        gates: gateResults
      }));
    }).catch(err => {
      res.writeHead(500, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({ error: err.message }));
    });
    return;
  }

  // 2. Full Port Sweep / Scan All Bridge Proxy (/api/scan_all)
  if (req.url === '/api/scan_all') {
    // Known key ports from scan_all_gates.py and system registry
    const defaultCheckPorts = [22, 88, 445, 3031, 3283, 3600, 5000, 5001, 5900, 6006, 7000, 7682, 7772, 7777, 7778, 7779, 7860, 8000, 8021, 8080, 8888, 11434, 17493, 61000, 64151, 64363];
    const net = require('net');
    const sweepPort = (port) => {
      return new Promise((resolve) => {
        const start = Date.now();
        const socket = new net.Socket();
        let isDone = false;
        socket.setTimeout(650);

        socket.on('connect', () => {
          if (isDone) return;
          isDone = true;
          const lat = Date.now() - start;
          socket.destroy();
          resolve({ port, alive: true, latency_ms: lat });
        });

        const onFail = () => {
          if (isDone) return;
          isDone = true;
          socket.destroy();
          resolve({ port, alive: false, latency_ms: 0 });
        };

        socket.on('timeout', onFail);
        socket.on('error', onFail);
        socket.connect(port, '127.0.0.1');
      });
    };

    Promise.all(defaultCheckPorts.map(sweepPort)).then(results => {
      const open = results.filter(r => r.alive);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        timestamp: new Date().toISOString(),
        total: results.length,
        open_count: open.length,
        open_ports: open,
        results
      }));
    }).catch(err => {
      res.writeHead(500, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: err.message }));
    });
    return;
  }

  // 2.6 OpenAI-Compatible & Cloud Providers Status (/api/providers)
  if (req.url === '/api/providers' && req.method === 'GET') {
    const gKey = process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY || '';
    const providers = [
      { id: 'google', label: 'Google Standard (Auto)', configured: isRealEnvKey(gKey), standardModel: geminiModelCache.lastWorking || 'auto' },
      ...Object.entries(OPENAI_PROVIDERS).map(([id, cfg]) => ({
        id,
        label: cfg.label,
        baseUrl: cfg.baseUrl,
        defaultModel: cfg.defaultModel,
        configured: !cfg.envKey ? true : isProviderKeyValid(id, process.env[cfg.envKey] || (cfg.envKey === 'GEMINI_API_KEY' ? gKey : ''))
      }))
    ];
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
    res.end(JSON.stringify({ providers }));
    return;
  }

  // 3. Sovereign Brain & Universal AI Gateway (/api/chat, /api/brain, /v1/chat/completions)
  if (req.url === '/api/chat' || req.url === '/api/brain' || req.url === '/v1/chat/completions') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', async () => {
      let parsed = {};
      try {
        parsed = JSON.parse(body || '{}');
      } catch (_) {}

      const userPrompt = parsed.message || parsed.prompt || (parsed.messages && parsed.messages[parsed.messages.length - 1]?.content) || '';
      const sysPrompt = String(parsed.systemPrompt || '').trim();
      const mode = parsed.mode || 'online';
      const provider = String(parsed.provider || 'auto').toLowerCase();
      const customEndpoint = String(parsed.endpoint || '').trim();
      const requestedModel = String(parsed.model || 'auto').trim();
      const clientApiKey = parsed.apiKey || '';
      const effectiveKey = clientApiKey || process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY || '';

      const candidateGeminiKeys = [];
      for (const k of [clientApiKey, process.env.GEMINI_API_KEY, process.env.GOOGLE_API_KEY, ...geminiKeyPool]) {
        const ks = String(k || '').trim();
        if (isRealEnvKey(ks) && !candidateGeminiKeys.includes(ks)) candidateGeminiKeys.push(ks);
      }

      // Helper to generate with Google Standard Auto-Discovered Model
      let lastGeminiError = '';
      const tryGemini = async (explicitModel = '') => {
        if (!candidateGeminiKeys.length) return null;
        try {
          const { GoogleGenAI } = require('@google/genai');
          const turnMessages = Array.isArray(parsed.messages)
            ? parsed.messages.filter(m => m && m.role !== 'system' && m.content)
            : [];
          const geminiContents = turnMessages.length > 0
            ? turnMessages.map(m => ({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: String(m.content) }] }))
            : userPrompt;

          const runChain = async () => {
            for (const apiKey of candidateGeminiKeys) {
              const ai = new GoogleGenAI({
                apiKey,
                httpOptions: { apiVersion: 'v1beta', headers: { 'User-Agent': 'aistudio-build' } }
              });
              const generateWith = async (modelName, useSearch = true) => {
                const cfg = {};
                if (sysPrompt) cfg.systemInstruction = sysPrompt;
                if (useSearch) cfg.tools = [{ googleSearch: {} }];
                const reqOpts = { model: modelName, contents: geminiContents };
                if (Object.keys(cfg).length) reqOpts.config = cfg;
                const res = await ai.models.generateContent(reqOpts);
                return { text: res.text || null, model: modelName };
              };
              const disc = await discoverGeminiModels(apiKey);
              if (disc.error) {
                lastGeminiError = `Google: ${disc.error}`;
                continue;
              }
              const models = (explicitModel && explicitModel !== 'auto')
                ? [explicitModel, ...disc.models.filter(m => m !== explicitModel)]
                : disc.models;

              for (const m of models) {
                try {
                  const out = await Promise.race([
                    generateWith(m, true).catch(err => {
                      if (/tool|search|grounding|429|quota|RESOURCE_EXHAUSTED/i.test(String(err?.message || ''))) return generateWith(m, false);
                      throw err;
                    }),
                    new Promise((_, reject) => setTimeout(() => reject(new Error('model timeout (10s)')), 10000))
                  ]);
                  if (out && out.text) {
                    geminiModelCache.lastWorking = m;
                    return out;
                  }
                } catch (err) {
                  lastGeminiError = `${m}: ${err.message}`;
                  console.error('[GEMINI-ERR]', lastGeminiError);
                  if (geminiModelCache.lastWorking === m) geminiModelCache.lastWorking = null;
                  if (/API key not valid|API_KEY_INVALID/i.test(lastGeminiError)) break;
                }
              }
            }
            return null;
          };

          const timeoutPromise = new Promise(res => setTimeout(() => {
            if (!lastGeminiError) lastGeminiError = 'timeout (28s)';
            res(null);
          }, 28000));

          return await Promise.race([runChain(), timeoutPromise]);
        } catch (err) {
          lastGeminiError = err.message;
          console.error('[GEMINI-ERR]', lastGeminiError);
          return null;
        }
      };

      const pickAutoCloudProvider = () => {
        if (customEndpoint) return 'custom';
        if (isRealEnvKey(process.env.OPENAI_BASE_URL)) return 'custom';
        if (isRealEnvKey(effectiveKey)) return 'google';
        for (const p of ['openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai']) {
          if (isProviderKeyValid(p, process.env[OPENAI_PROVIDERS[p].envKey])) return p;
        }
        return 'google';
      };

      const startTime = Date.now();

      // 1. ONLINE CLOUD / UNIVERSAL OPENAI-COMPATIBLE MODE
      if (mode === 'online') {
        const chosenProvider = (provider === 'auto') ? pickAutoCloudProvider() : provider;
        const allErrors = [];

        if (chosenProvider !== 'google') {
          const oaiRes = await callOpenAICompatible({
            provider: chosenProvider,
            endpoint: customEndpoint,
            model: requestedModel,
            messages: parsed.messages,
            systemPrompt: sysPrompt
          });
          const latency = Date.now() - startTime;
          if (oaiRes && oaiRes.text) {
            res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
            res.end(JSON.stringify({
              reply: oaiRes.text,
              reasoning: oaiRes.reasoning || null,
              mode: 'online',
              provider: oaiRes.provider || chosenProvider,
              model: oaiRes.model,
              latency_ms: latency
            }));
            return;
          }
          if (oaiRes?.error) allErrors.push(oaiRes.error);
          if (provider !== 'auto' || !isRealEnvKey(effectiveKey)) {
            res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
            res.end(JSON.stringify({
              reply: `⚠️ [CLOUD OFFLINE] تعذر الاتصال بمزود ${chosenProvider}: ${oaiRes?.error || 'غير متاح'}`,
              mode: 'cloud_offline',
              model: `${chosenProvider} (غير متصل)`,
              latency_ms: latency
            }));
            return;
          }
        }

        const geminiRes = await tryGemini(requestedModel);
        if (geminiRes && geminiRes.text) {
          const latency = Date.now() - startTime;
          res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
          res.end(JSON.stringify({
            reply: geminiRes.text,
            mode: 'online',
            provider: 'Google Standard',
            model: geminiRes.model,
            latency_ms: latency
          }));
          return;
        }
        if (lastGeminiError) allErrors.push(lastGeminiError);

        if (provider === 'auto') {
          for (const altP of ['openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai']) {
            if (altP === chosenProvider) continue;
            if (isProviderKeyValid(altP, process.env[OPENAI_PROVIDERS[altP].envKey])) {
              const altRes = await callOpenAICompatible({
                provider: altP, endpoint: '', model: requestedModel, messages: parsed.messages, systemPrompt: sysPrompt
              });
              if (altRes && altRes.text) {
                const latency = Date.now() - startTime;
                res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
                res.end(JSON.stringify({
                  reply: altRes.text,
                  reasoning: altRes.reasoning || null,
                  mode: 'online',
                  provider: altRes.provider || altP,
                  model: altRes.model,
                  latency_ms: latency
                }));
                return;
              }
              if (altRes?.error) allErrors.push(altRes.error);
            }
          }
        }
        const latency = Date.now() - startTime;
        const reasonNote = allErrors.length ? `\nتفاصيل الاتصال: ${allErrors.join(' | ')}` : '';
        const replyText =
          `⚠️ [CLOUD OFFLINE] تعذر الحصول على رد من السحابة (${candidateGeminiKeys.length ? 'تعذر الاتصال بالخادم السحابي' : 'المزود غير مفعل'}).${reasonNote}`;
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
        res.end(JSON.stringify({
          reply: replyText,
          mode: 'cloud_offline',
          model: 'Cloud (غير متصل)',
          latency_ms: latency
        }));
        return;
      }

      // 2. LOCAL MODE: Custom local OpenAI endpoint OR Port 7777
      if (mode === 'local' && (customEndpoint || ['ollama', 'lmstudio'].includes(provider))) {
        const localOai = await callOpenAICompatible({
          provider: customEndpoint ? 'custom' : provider,
          endpoint: customEndpoint,
          model: requestedModel,
          messages: parsed.messages,
          systemPrompt: sysPrompt
        });
        const latency = Date.now() - startTime;
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
        if (localOai && localOai.text) {
          res.end(JSON.stringify({
            reply: localOai.text,
            reasoning: localOai.reasoning || null,
            mode: 'local',
            provider: localOai.provider || provider,
            model: localOai.model,
            latency_ms: latency
          }));
        } else {
          res.end(JSON.stringify({
            reply: `⚠️ محرك الذكاء المحلي (${customEndpoint || provider}) غير متصل حالياً: ${localOai?.error || 'OFFLINE'}`,
            mode: 'local_offline',
            model: `${provider} (غير متصل)`,
            latency_ms: latency
          }));
        }
        return;
      }

      const tryLocal7777 = () => {
        return new Promise((resolve) => {
          let resolved = false;
          let probeTimer = null;
          const done = (val) => {
            if (!resolved) {
              resolved = true;
              if (probeTimer) clearTimeout(probeTimer);
              resolve(val);
            }
          };

          probeTimer = setTimeout(() => done(null), 500);

          try {
            const net = require('net');
            const s = new net.Socket();
            s.setTimeout(400);
            s.on('connect', async () => {
              if (probeTimer) { clearTimeout(probeTimer); probeTimer = null; }
              s.destroy();
              const forwardMessages = Array.isArray(parsed.messages) && parsed.messages.length > 0
                ? parsed.messages
                : (sysPrompt ? [{ role: 'system', content: sysPrompt }, { role: 'user', content: userPrompt }] : [{ role: 'user', content: userPrompt }]);
              let localModel = (requestedModel && requestedModel !== 'auto') ? requestedModel : '';
              if (!localModel) localModel = await discoverOpenAIModel('http://127.0.0.1:7777/v1');
              const payloadObj = { messages: forwardMessages, temperature: 0.7, max_tokens: 1024 };
              if (localModel) payloadObj.model = localModel;
              const payload = JSON.stringify(payloadObj);

              const brainReq = http.request({
                hostname: '127.0.0.1',
                port: 7777,
                path: '/v1/chat/completions',
                method: 'POST',
                headers: {
                  'Content-Type': 'application/json',
                  'Content-Length': Buffer.byteLength(payload)
                },
                timeout: 120000
              }, brainRes => {
                let resData = '';
                brainRes.on('data', c => { resData += c; });
                brainRes.on('end', () => {
                  try {
                    const j = JSON.parse(resData);
                    const msg = j.choices?.[0]?.message;
                    const replyText = msg?.content || msg?.reasoning_content || j.reply || j.error?.message || '';
                    const reasoning = (msg?.content && msg?.reasoning_content) ? msg.reasoning_content : null;
                    if (replyText) {
                      return done({
                        reply: replyText,
                        reasoning: reasoning,
                        timings: j.timings || null,
                        model: j.model || localModel || 'Local OpenAI (:7777)'
                      });
                    }
                  } catch (_) {}
                  done(null);
                });
              });

              brainReq.on('error', () => done(null));
              brainReq.on('timeout', () => {
                try { brainReq.destroy(); } catch (_) {}
                done(null);
              });
              brainReq.write(payload);
              brainReq.end();
            });

            s.on('timeout', () => { s.destroy(); done(null); });
            s.on('error', () => { s.destroy(); done(null); });
            s.connect(7777, '127.0.0.1');
          } catch (_) {
            done(null);
          }
        });
      };

      if (mode === 'local') {
        const localData = await tryLocal7777();
        const latency = Date.now() - startTime;
        if (localData) {
          res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
          res.end(JSON.stringify({
            reply: localData.reply,
            reasoning: localData.reasoning || null,
            timings: localData.timings || null,
            mode: 'local',
            model: localData.model,
            latency_ms: latency
          }));
          return;
        }
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
        res.end(JSON.stringify({
          reply: '⚠️ محرك العقل المحلي على المنفذ 7777 غير متصل حالياً بهذا الخادم (Port 7777 Offline). لتشغيله محلياً تأكد من تشغيل llama-server على جهاز الماك وفتح الرابط المحلي، أو التبديل إلى الوضع السحابي.',
          mode: 'local_offline',
          model: 'Local :7777 (غير متصل)',
          latency_ms: latency
        }));
        return;
      }

      // 3. HYBRID AUTO MODE (Local First, Cloud Second)
      const localData = await tryLocal7777();
      if (localData) {
        const latency = Date.now() - startTime;
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
        res.end(JSON.stringify({
          reply: localData.reply,
          reasoning: localData.reasoning || null,
          timings: localData.timings || null,
          mode: 'local',
          model: localData.model,
          latency_ms: latency
        }));
        return;
      }

      const fallbackGemini = await tryGemini(requestedModel);
      const finalLatency = Date.now() - startTime;
      if (fallbackGemini && fallbackGemini.text) {
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
        res.end(JSON.stringify({
          reply: fallbackGemini.text,
          mode: 'hybrid_cloud',
          model: `${fallbackGemini.model} (تحويل تلقائي بعد فحص 7777)`,
          latency_ms: finalLatency
        }));
        return;
      }

      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({
        reply: '⚠️ محرك العقل على المنفذ 7777 غير متصل حالياً بهذا الخادم (Port 7777 Offline).',
        mode: 'local_offline',
        model: 'Local :7777 (غير متصل)',
        latency_ms: finalLatency
      }));
    });
    return;
  }

  // 4. Image Capsule Analysis endpoint (/api/analyze-image)
  if (req.url === '/api/analyze-image' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      let parsed = {};
      try { parsed = JSON.parse(body || '{}'); } catch (_) {}
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({
        status: 'OK',
        filename: parsed.filename || 'unknown',
        message: 'تم استلام بيانات الصورة وتوثيق الختم من الخادم بنجاح.'
      }));
    });
    return;
  }

  // Route shortcuts
  let reqPath = decodeURI(req.url.split('?')[0]);
  if (reqPath === '/gates' || reqPath === '/matrix') {
    reqPath = '/gates_74_7CLI2.html';
  } else if (reqPath === '/chat') {
    reqPath = '/chat.html';
  } else if (reqPath === '/' || reqPath === '') {
    reqPath = '/index.html';
  }

  const safePath = path.normalize(reqPath).replace(/^(\.\.[\/\\])+/, '');
  let filePath = path.join(__dirname, safePath);

  fs.stat(filePath, (err, stats) => {
    if (err || !stats.isFile()) {
      // Fallback to index.html for SPA / direct routes
      filePath = path.join(__dirname, 'index.html');
    }

    const ext = path.extname(filePath).toLowerCase();
    const contentType = MIME_TYPES[ext] || 'application/octet-stream';

    fs.readFile(filePath, (readErr, content) => {
      if (readErr) {
        res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('500 Internal Server Error');
        return;
      }
      res.writeHead(200, {
        'Content-Type': contentType,
        'Cache-Control': 'no-cache, no-store, must-revalidate'
      });
      res.end(content);
    });
  });
});

server.listen(PORT, HOST, () => {
  console.log(`[seVeN Sovereign Server] Listening on http://${HOST}:${PORT}`);
});
