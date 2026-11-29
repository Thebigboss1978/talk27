const https = require('https');
const http = require('http');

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

const isRealEnvKey = (v) => {
  const s = cleanEnvVal(v);
  return Boolean(s && !/^MY_/i.test(s) && s.length > 4);
};

const isProviderKeyValid = (pid, v) => {
  if (!isRealEnvKey(v)) return false;
  const s = cleanEnvVal(v);
  if (pid === 'google' || pid === 'google_openai') return true;
  if (s.startsWith('AIza')) return false;
  if (pid === 'groq' && !s.startsWith('gsk_')) return false;
  return true;
};

const EXCLUDED_MODEL_TOKENS = [
  '1.5', '2.0', 'gemini-pro', 'imagen', 'veo', 'lyria', 'tts',
  'live', 'transcribe', 'audio', 'image', 'aqa', 'robotics',
  'computer-use', 'deep-research', 'nano-banana', 'genie', 'embedding',
  'gemma-2', 'learnlm'
];

const geminiModelCache = { models: [], fetchedAt: 0, lastWorking: null, keyHash: '' };

const OPENAI_PROVIDERS = {
  openai:        { label: 'OpenAI',              baseUrl: 'https://api.openai.com/v1',                               envKey: 'OPENAI_API_KEY',     defaultModel: 'auto' },
  openrouter:    { label: 'OpenRouter',          baseUrl: 'https://openrouter.ai/api/v1',                            envKey: 'OPENROUTER_API_KEY', defaultModel: 'auto' },
  groq:          { label: 'Groq',                baseUrl: 'https://api.groq.com/openai/v1',                          envKey: 'GROQ_API_KEY',       defaultModel: 'auto' },
  deepseek:      { label: 'DeepSeek',            baseUrl: 'https://api.deepseek.com/v1',                             envKey: 'DEEPSEEK_API_KEY',   defaultModel: 'auto' },
  mistral:       { label: 'Mistral',             baseUrl: 'https://api.mistral.ai/v1',                               envKey: 'MISTRAL_API_KEY',    defaultModel: 'auto' },
  together:      { label: 'Together AI',         baseUrl: 'https://api.together.xyz/v1',                             envKey: 'TOGETHER_API_KEY',   defaultModel: 'auto' },
  xai:           { label: 'xAI (Grok)',          baseUrl: 'https://api.x.ai/v1',                                     envKey: 'XAI_API_KEY',        defaultModel: 'auto' },
  google_openai: { label: 'Google (OpenAI API)', baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai', envKey: 'GEMINI_API_KEY',     defaultModel: 'auto' },
  custom:        { label: 'Custom OpenAI',       baseUrl: cleanEnvVal(process.env.OPENAI_BASE_URL || ''),            envKey: 'OPENAI_API_KEY',     defaultModel: cleanEnvVal(process.env.OPENAI_MODEL || '') || 'auto' }
};

function requestJsonUrl(targetUrl, method = 'GET', headers = {}, bodyStr = null, timeoutMs = 20000) {
  return new Promise((resolve) => {
    try {
      const u = new URL(targetUrl);
      const lib = u.protocol === 'https:' ? https : http;
      const reqHeaders = { 'User-Agent': 'seven-vercel-gateway', ...headers };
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

async function discoverGeminiModels(apiKey) {
  const now = Date.now();
  const keySig = apiKey.slice(-6);
  if (!geminiModelCache.models.length || geminiModelCache.keyHash !== keySig || (now - geminiModelCache.fetchedAt > 300000)) {
    const out = await requestJsonUrl(
      `https://generativelanguage.googleapis.com/v1beta/models?key=${encodeURIComponent(apiKey)}`,
      'GET',
      {},
      null,
      5000
    );
    if (out.status === 400 || out.status === 401 || out.status === 403) {
      const msg = out.data?.error?.message || `HTTP ${out.status}`;
      return { models: [], error: msg };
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

async function discoverOpenAIModels(baseUrl, apiKey = '') {
  try {
    const cleanBase = baseUrl.replace(/\/chat\/completions\/?$/, '').replace(/\/+$/, '');
    const modelsUrl = cleanBase.endsWith('/v1') || cleanBase.includes('/v1beta/') ? `${cleanBase}/models` : `${cleanBase}/v1/models`;
    const headers = isRealEnvKey(apiKey) ? { Authorization: `Bearer ${cleanEnvVal(apiKey)}` } : {};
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

function getEnvKey(name) {
  return cleanEnvVal(process.env[name] || '');
}

function getAnyEnvKey(names) {
  for (const n of names) {
    const v = getEnvKey(n);
    if (isRealEnvKey(v)) return v;
  }
  return '';
}

async function callOpenAICompatible({ provider = 'custom', endpoint = '', model = 'auto', messages = [], systemPrompt = '', userPrompt = '' }) {
  const cfg = OPENAI_PROVIDERS[provider] || OPENAI_PROVIDERS.custom;
  const targetBase = (endpoint || cfg.baseUrl || '').trim();
  if (!targetBase) return { error: `عنوان المزود (${provider}) غير مضبوط.` };

  let parsedUrl;
  try { parsedUrl = new URL(targetBase); } catch (_) { return { error: 'رابط نقطة النهاية غير صالح.' }; }
  if (parsedUrl.protocol !== 'http:' && parsedUrl.protocol !== 'https:') {
    return { error: 'يُسمح فقط ببروتوكول HTTP/HTTPS.' };
  }

  const chatUrl = targetBase.endsWith('/chat/completions')
    ? targetBase
    : `${targetBase.replace(/\/+$/, '')}/chat/completions`;

  const envKeyName = cfg.envKey || 'OPENAI_API_KEY';
  const apiKey = envKeyName
    ? (envKeyName === 'GEMINI_API_KEY'
        ? getAnyEnvKey(['GEMINI_API_KEY', 'GOOGLE_API_KEY', 'GOOGLE_GENERATIVE_AI_API_KEY', 'GOOGLE_GEMINI_API_KEY', 'NEXT_PUBLIC_GEMINI_API_KEY', 'VITE_GEMINI_API_KEY'])
        : envKeyName === 'OPENAI_API_KEY'
          ? getAnyEnvKey(['OPENAI_API_KEY', 'OPENAI_KEY'])
          : getEnvKey(envKeyName))
    : '';
  if (envKeyName && !isRealEnvKey(apiKey)) {
    return { error: `مفتاح ${envKeyName} غير واصل إلى خادم Vercel لهذا النشر.` };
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
    : (systemPrompt ? [{ role: 'system', content: systemPrompt }, { role: 'user', content: userPrompt }] : [{ role: 'user', content: userPrompt }]);

  const headers = { 'Content-Type': 'application/json' };
  if (isRealEnvKey(apiKey)) headers.Authorization = `Bearer ${apiKey}`;

  let lastErr = '';
  for (const chosenModel of candidates) {
    const payloadObj = { messages: fwdMessages, temperature: 0.7, max_tokens: 1024 };
    if (chosenModel && chosenModel !== 'default' && chosenModel !== 'auto') payloadObj.model = chosenModel;

    const res = await requestJsonUrl(chatUrl, 'POST', headers, JSON.stringify(payloadObj), 20000);
    if (res.error) {
      lastErr = res.error;
      continue;
    }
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

function readJsonBody(req) {
  return new Promise((resolve) => {
    if (req.body && typeof req.body === 'object') return resolve(req.body);
    if (typeof req.body === 'string') {
      try { return resolve(JSON.parse(req.body || '{}')); } catch (_) { return resolve({}); }
    }
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', () => {
      try { resolve(JSON.parse(raw || '{}')); } catch (_) { resolve({}); }
    });
    req.on('error', () => resolve({}));
  });
}

module.exports = async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', '*');

  if (req.method === 'OPTIONS') {
    return res.status(204).end();
  }

  const envGeminiKeys = [];
  for (const k of [
    getEnvKey('GEMINI_API_KEY'),
    getEnvKey('GOOGLE_API_KEY'),
    getEnvKey('GOOGLE_GENERATIVE_AI_API_KEY'),
    getEnvKey('GOOGLE_GEMINI_API_KEY'),
    getEnvKey('NEXT_PUBLIC_GEMINI_API_KEY'),
    getEnvKey('VITE_GEMINI_API_KEY')
  ]) {
    if (isRealEnvKey(k) && !envGeminiKeys.includes(k)) envGeminiKeys.push(k);
  }

  if (req.method === 'GET') {
    const detected = {
      google: envGeminiKeys.length > 0,
      openai: isProviderKeyValid('openai', getAnyEnvKey(['OPENAI_API_KEY', 'OPENAI_KEY'])),
      openrouter: isProviderKeyValid('openrouter', getEnvKey('OPENROUTER_API_KEY')),
      groq: isProviderKeyValid('groq', getEnvKey('GROQ_API_KEY')),
      deepseek: isProviderKeyValid('deepseek', getEnvKey('DEEPSEEK_API_KEY')),
      mistral: isProviderKeyValid('mistral', getEnvKey('MISTRAL_API_KEY')),
      together: isProviderKeyValid('together', getEnvKey('TOGETHER_API_KEY')),
      xai: isProviderKeyValid('xai', getEnvKey('XAI_API_KEY'))
    };
    return res.status(200).json({ status: 'ok', runtime: 'vercel-serverless', endpoint: '/api/chat', providers_detected: detected });
  }

  const parsed = await readJsonBody(req);
  const userPrompt = parsed.message || parsed.prompt || (parsed.messages && parsed.messages[parsed.messages.length - 1]?.content) || '';
  const sysPrompt = String(parsed.systemPrompt || '').trim();
  const mode = parsed.mode || 'online';
  const provider = String(parsed.provider || 'auto').toLowerCase();
  const customEndpoint = String(parsed.endpoint || '').trim();
  const requestedModel = String(parsed.model || 'auto').trim();
  const clientApiKey = cleanEnvVal(parsed.apiKey || '');

  const candidateGeminiKeys = [];
  for (const k of [clientApiKey, ...envGeminiKeys]) {
    if (isRealEnvKey(k) && !candidateGeminiKeys.includes(k)) candidateGeminiKeys.push(k);
  }
  const effectiveKey = candidateGeminiKeys[0] || '';

  if (mode === 'local') {
    return res.status(200).json({
      reply: '⚠️ الوضع المحلي (127.0.0.1:7777) يعمل على جهازك فقط وليس من استضافة Vercel السحابية.',
      mode: 'local_offline',
      model: 'Local :7777 (غير متاح سحابياً)',
      latency_ms: 0
    });
  }

  let lastGeminiError = '';
  const tryGemini = async (explicitModel = '') => {
    if (!candidateGeminiKeys.length) return null;
    try {
      let GoogleGenAI = null;
      try { ({ GoogleGenAI } = require('@google/genai')); } catch (_) {}
      const turnMessages = Array.isArray(parsed.messages)
        ? parsed.messages.filter((m) => m && m.role !== 'system' && m.content)
        : [];
      const geminiContents = turnMessages.length > 0
        ? turnMessages.map((m) => ({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: String(m.content) }] }))
        : [{ role: 'user', parts: [{ text: String(userPrompt) }] }];

      const runChain = async () => {
        for (const apiKey of candidateGeminiKeys) {
          const ai = GoogleGenAI ? new GoogleGenAI({
            apiKey,
            httpOptions: { apiVersion: 'v1beta' }
          }) : null;
          const generateWith = async (modelName, useSearch = true) => {
            if (ai) {
              const cfg = {};
              if (sysPrompt) cfg.systemInstruction = sysPrompt;
              if (useSearch) cfg.tools = [{ googleSearch: {} }];
              const reqOpts = { model: modelName, contents: geminiContents };
              if (Object.keys(cfg).length) reqOpts.config = cfg;
              const out = await ai.models.generateContent(reqOpts);
              return { text: out.text || null, model: modelName };
            }
            const restBody = { contents: geminiContents };
            if (sysPrompt) restBody.systemInstruction = { parts: [{ text: sysPrompt }] };
            if (useSearch) restBody.tools = [{ googleSearch: {} }];
            const resRest = await requestJsonUrl(
              `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(modelName)}:generateContent?key=${encodeURIComponent(apiKey)}`,
              'POST',
              { 'Content-Type': 'application/json' },
              JSON.stringify(restBody),
              10000
            );
            if (resRest.error) throw new Error(resRest.error);
            if (resRest.status >= 400) {
              throw new Error(resRest.data?.error?.message || `HTTP ${resRest.status}`);
            }
            const parts = resRest.data?.candidates?.[0]?.content?.parts || [];
            const txt = parts.map((p) => p.text || '').join('').trim();
            return { text: txt || null, model: modelName };
          };
          const disc = await discoverGeminiModels(apiKey);
          if (disc.error) {
            lastGeminiError = `Google: ${disc.error}`;
            continue;
          }
          const models = (explicitModel && explicitModel !== 'auto')
            ? [explicitModel, ...disc.models.filter((m) => m !== explicitModel)]
            : disc.models;

          for (const m of models) {
            try {
              const out = await Promise.race([
                generateWith(m, true).catch((err) => {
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
              if (geminiModelCache.lastWorking === m) geminiModelCache.lastWorking = null;
              if (/API key not valid|API_KEY_INVALID/i.test(lastGeminiError)) break;
            }
          }
        }
        return null;
      };

      const timeoutPromise = new Promise((resolve) => setTimeout(() => {
        if (!lastGeminiError) lastGeminiError = 'timeout (25s)';
        resolve(null);
      }, 25000));

      return await Promise.race([runChain(), timeoutPromise]);
    } catch (err) {
      lastGeminiError = err.message;
      return null;
    }
  };

  const pickAutoCloudProvider = () => {
    if (customEndpoint) return 'custom';
    if (isRealEnvKey(getEnvKey('OPENAI_BASE_URL'))) return 'custom';
    if (isRealEnvKey(effectiveKey)) return 'google';
    for (const p of ['openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai']) {
      const kVal = p === 'openai' ? getAnyEnvKey(['OPENAI_API_KEY', 'OPENAI_KEY']) : getEnvKey(OPENAI_PROVIDERS[p].envKey);
      if (isProviderKeyValid(p, kVal)) return p;
    }
    return 'google';
  };

  const startTime = Date.now();
  const chosenProvider = (provider === 'auto') ? pickAutoCloudProvider() : provider;
  const allErrors = [];

  if (chosenProvider !== 'google') {
    const oaiRes = await callOpenAICompatible({
      provider: chosenProvider,
      endpoint: customEndpoint,
      model: requestedModel,
      messages: parsed.messages,
      systemPrompt: sysPrompt,
      userPrompt
    });
    const latency = Date.now() - startTime;
    if (oaiRes && oaiRes.text) {
      return res.status(200).json({
        reply: oaiRes.text,
        reasoning: oaiRes.reasoning || null,
        mode: 'online',
        provider: oaiRes.provider || chosenProvider,
        model: oaiRes.model,
        latency_ms: latency
      });
    }
    if (oaiRes?.error) allErrors.push(oaiRes.error);
    if (provider !== 'auto' || !isRealEnvKey(effectiveKey)) {
      return res.status(200).json({
        reply: `⚠️ [CLOUD OFFLINE] تعذر الاتصال بمزود ${chosenProvider}: ${oaiRes?.error || 'غير متاح'}`,
        mode: 'cloud_offline',
        model: `${chosenProvider} (غير متصل)`,
        latency_ms: latency
      });
    }
  }

  const geminiRes = await tryGemini(requestedModel);
  if (geminiRes && geminiRes.text) {
    return res.status(200).json({
      reply: geminiRes.text,
      mode: 'online',
      provider: 'Google Standard',
      model: geminiRes.model,
      latency_ms: Date.now() - startTime
    });
  }
  if (lastGeminiError) allErrors.push(lastGeminiError);

  if (provider === 'auto') {
    for (const altP of ['openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai']) {
      if (altP === chosenProvider) continue;
      const kVal = altP === 'openai' ? getAnyEnvKey(['OPENAI_API_KEY', 'OPENAI_KEY']) : getEnvKey(OPENAI_PROVIDERS[altP].envKey);
      if (isProviderKeyValid(altP, kVal)) {
        const altRes = await callOpenAICompatible({
          provider: altP,
          endpoint: '',
          model: requestedModel,
          messages: parsed.messages,
          systemPrompt: sysPrompt,
          userPrompt
        });
        if (altRes && altRes.text) {
          return res.status(200).json({
            reply: altRes.text,
            reasoning: altRes.reasoning || null,
            mode: 'online',
            provider: altRes.provider || altP,
            model: altRes.model,
            latency_ms: Date.now() - startTime
          });
        }
        if (altRes?.error) allErrors.push(altRes.error);
      }
    }
  }

  const reasonNote = allErrors.length ? `\nتفاصيل الاتصال: ${allErrors.join(' | ')}` : '';
  const hasAnyProvider = candidateGeminiKeys.length > 0 || ['openai', 'openrouter', 'groq', 'deepseek', 'mistral', 'together', 'xai'].some((p) => {
    const val = p === 'openai' ? getAnyEnvKey(['OPENAI_API_KEY', 'OPENAI_KEY']) : getEnvKey(OPENAI_PROVIDERS[p].envKey);
    return isProviderKeyValid(p, val);
  });
  return res.status(200).json({
    reply: `⚠️ [CLOUD OFFLINE] ${hasAnyProvider ? 'تعذر الاتصال بالخادم السحابي.' : 'لا توجد مفاتيح مفعّلة واصلة لهذا النشر في Vercel Environment Variables (تأكد من إضافتها في Production/All Environments ثم Redeploy).'}${reasonNote}`,
    mode: 'cloud_offline',
    model: 'Cloud (غير متصل)',
    latency_ms: Date.now() - startTime
  });
};
