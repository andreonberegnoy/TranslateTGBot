(() => {
  const tg = window.Telegram?.WebApp;
  if (tg) {
    tg.expand();
    tg.enableClosingConfirmation();
  }

  const params = new URLSearchParams(location.search);
  const targetLang = params.get("target") || "FI";
  const vadMs = parseInt(params.get("vad") || "1500", 10);
  const userId = tg?.initDataUnsafe?.user?.id || null;

  const LANGUAGES = {
    "FI":    { label: "FI", flag: "🇫🇮", name: "Финский",      indicator: "Käännetään..." },
    "EN-GB": { label: "EN", flag: "🇬🇧", name: "Английский",   indicator: "Translating..." },
    "DE":    { label: "DE", flag: "🇩🇪", name: "Немецкий",     indicator: "Übersetzen..." },
    "ES":    { label: "ES", flag: "🇪🇸", name: "Испанский",    indicator: "Traduciendo..." },
    "FR":    { label: "FR", flag: "🇫🇷", name: "Французский",  indicator: "Traduction..." },
    "PT-PT": { label: "PT", flag: "🇵🇹", name: "Португальский",indicator: "Traduzindo..." },
    "UK":    { label: "UK", flag: "🇺🇦", name: "Украинский",   indicator: "Перекладаю..." },
  };

  let currentLang = targetLang;

  function applyLang(lang) {
    currentLang = lang;
    const info = LANGUAGES[lang] || { label: lang, flag: "🌍", name: lang, indicator: "Переводю..." };
    document.getElementById("header-lang").textContent = `RU ↔ ${info.label}`;
    const fiBtn = document.getElementById("btn-fi");
    fiBtn.querySelector("span:nth-child(2)").textContent = info.flag + " " + info.label;
  }

  applyLang(currentLang);

  // ── Voice & settings state (localStorage) ──
  const VOICES = {
    "alloy":   "Alloy",
    "echo":    "Echo",
    "fable":   "Fable",
    "onyx":    "Onyx",
    "nova":    "Nova",
    "shimmer": "Shimmer",
  };
  let voiceMe    = localStorage.getItem("voice_me")    || "nova";
  let voiceOther = localStorage.getItem("voice_other") || "onyx";
  let autoplay   = localStorage.getItem("autoplay")    === "on";
  let swapBtns   = localStorage.getItem("buttons_swap") !== "off"; // default ON (RU справа)

  function saveVoices() {
    localStorage.setItem("voice_me",      voiceMe);
    localStorage.setItem("voice_other",   voiceOther);
    localStorage.setItem("autoplay",      autoplay  ? "on" : "off");
    localStorage.setItem("buttons_swap",  swapBtns  ? "on" : "off");
  }

  function applySwap() {
    const ru = document.getElementById("btn-ru");
    const fi = document.getElementById("btn-fi");
    if (swapBtns) {
      ru.style.order = "2";
      fi.style.order = "1";
    } else {
      ru.style.order = "1";
      fi.style.order = "2";
    }
  }

  applySwap();

  function voiceLabel(v) { return (VOICES[v] || v).split(" — ")[0]; }

  function refreshMainScreen() {
    const langInfo = LANGUAGES[currentLang] || {};
    document.getElementById("val-lang").textContent       = langInfo.label || currentLang;
    document.getElementById("val-voice-me").textContent    = voiceLabel(voiceMe);
    document.getElementById("val-voice-other").textContent = voiceLabel(voiceOther);
    const togAuto = document.getElementById("toggle-autoplay");
    autoplay ? togAuto.classList.add("on") : togAuto.classList.remove("on");
    const togSwap = document.getElementById("toggle-swap");
    swapBtns ? togSwap.classList.add("on") : togSwap.classList.remove("on");
  }

  function showScreen(id) {
    ["settings-main","settings-lang","settings-voice-me","settings-voice-other"]
      .forEach(s => document.getElementById(s).style.display = s === id ? "block" : "none");
  }

  // ── Settings overlay ──
  const overlay = document.getElementById("settings-overlay");

  function openSettings(e) {
    e.preventDefault(); e.stopPropagation();
    refreshMainScreen();
    showScreen("settings-main");
    overlay.style.display = "flex";
  }

  const settingsBtn = document.getElementById("settings-btn");
  settingsBtn.addEventListener("touchend", openSettings, { passive: false });
  settingsBtn.addEventListener("click",    openSettings);

  overlay.addEventListener("touchend", e => { if (e.target === overlay) { e.preventDefault(); overlay.style.display = "none"; } }, { passive: false });
  overlay.addEventListener("click",    e => { if (e.target === overlay) overlay.style.display = "none"; });

  // ── Row: язык ──
  document.getElementById("row-lang").addEventListener("click", () => {
    const list = document.getElementById("lang-list");
    list.innerHTML = "";
    Object.entries(LANGUAGES).forEach(([code, info]) => {
      const el = document.createElement("div");
      el.className = "lang-option" + (code === currentLang ? " active" : "");
      el.innerHTML = `<span>${info.flag} ${info.name}</span><span class="check">✓</span>`;
      el.addEventListener("click", () => {
        applyLang(code);
        if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "set_lang", lang: code }));
        showScreen("settings-main");
        refreshMainScreen();
      });
      list.appendChild(el);
    });
    showScreen("settings-lang");
  });
  document.getElementById("back-lang").addEventListener("click", () => showScreen("settings-main"));

  // ── Row: мой голос ──
  function buildVoiceList(containerId, current, onSelect) {
    const c = document.getElementById(containerId);
    c.innerHTML = "";
    Object.entries(VOICES).forEach(([v, label]) => {
      const el = document.createElement("div");
      el.className = "voice-option" + (v === current ? " active" : "");

      const testBtn = document.createElement("button");
      testBtn.className = "play-btn";
      testBtn.textContent = "▶";
      testBtn.style.marginLeft = "8px";
      testBtn.style.flexShrink = "0";
      testBtn.addEventListener("click", e => {
        e.stopPropagation();
        playTTS("Привет, это тестовый голос.", v, testBtn, false, "ru");
      });

      el.innerHTML = `<span style="flex:1">${label}</span><span class="check">✓</span>`;
      el.appendChild(testBtn);

      el.addEventListener("click", () => { onSelect(v); showScreen("settings-main"); refreshMainScreen(); saveVoices(); });
      c.appendChild(el);
    });
  }

  document.getElementById("row-voice-me").addEventListener("click", () => {
    buildVoiceList("voice-list-me", voiceMe, v => voiceMe = v);
    showScreen("settings-voice-me");
  });
  document.getElementById("back-voice-me").addEventListener("click", () => showScreen("settings-main"));

  // ── Row: голос собеседника ──
  document.getElementById("row-voice-other").addEventListener("click", () => {
    buildVoiceList("voice-list-other", voiceOther, v => voiceOther = v);
    showScreen("settings-voice-other");
  });
  document.getElementById("back-voice-other").addEventListener("click", () => showScreen("settings-main"));

  // ── Toggle: автопроигрывание ──
  document.getElementById("toggle-autoplay").addEventListener("click", () => {
    autoplay = !autoplay;
    saveVoices();
    refreshMainScreen();
  });

  // ── Toggle: RU справа ──
  document.getElementById("toggle-swap").addEventListener("click", () => {
    swapBtns = !swapBtns;
    saveVoices();
    refreshMainScreen();
    applySwap();
  });

  // ── TTS playback ──
  let currentAudio = null;
  let ttsQueue = [];
  let ttsPlaying = false;

  async function playTTS(text, voice, btn, queued = false, lang = "ru") {
    // Если нажали ▶ на уже играющей кнопке — стоп
    if (!queued && btn.classList.contains("playing")) {
      if (currentAudio) { currentAudio.pause(); currentAudio = null; }
      btn.textContent = "▶"; btn.classList.remove("playing");
      ttsPlaying = false; ttsQueue = [];
      return;
    }

    // Если сейчас уже что-то играет — ставим в очередь
    if (!queued && ttsPlaying) {
      ttsQueue.push({ text, voice, btn });
      return;
    }

    ttsPlaying = true;
    btn.textContent = "⏹"; btn.classList.add("playing");

    try {
      const url = `/tts?text=${encodeURIComponent(text)}&voice=${voice}&lang=${encodeURIComponent(lang)}`;
      const resp = await fetch(url);
      if (!resp.ok) throw new Error("TTS error");
      const blob = await resp.blob();
      const blobUrl = URL.createObjectURL(blob);
      const audio = new Audio(blobUrl);
      currentAudio = audio;

      await new Promise((resolve) => {
        audio.onended  = resolve;
        audio.onerror  = resolve;
        audio.play().catch(resolve);
      });

      URL.revokeObjectURL(blobUrl);
    } catch {
      // silent fail
    }

    btn.textContent = "▶"; btn.classList.remove("playing");
    currentAudio = null;

    // Следующий в очереди
    if (ttsQueue.length > 0) {
      const next = ttsQueue.shift();
      playTTS(next.text, next.voice, next.btn, true, next.lang);
    } else {
      ttsPlaying = false;
    }
  }

  const MAX_MS = 90_000;
  const SILENCE_THRESHOLD = 8;
  const SILENCE_FRAMES = Math.ceil(vadMs / 33);

  const feed = document.getElementById("feed");
  const empty = document.getElementById("empty");
  const btnRu = document.getElementById("btn-ru");
  const btnFi = document.getElementById("btn-fi");

  let ws = null;
  let mediaRecorder = null;
  let audioChunks = [];
  let recording = false;
  let activeButton = null;
  let silenceCount = 0;
  let recordingTimeout = null;
  let audioCtx = null;
  let analyser = null;
  let vadInterval = null;
  let stream = null;
  let pendingBubble = null;
  let recordedMime = "audio/webm";

  function connectWS() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);

    ws.onopen = () => {
      ws.send(JSON.stringify({ user_id: userId, target_lang: targetLang }));
    };

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === "result") onResult(msg);
      else if (msg.type === "error") onError(msg.message);
    };

    ws.onclose = () => {
      setTimeout(connectWS, 2000);
    };
  }

  function showEmpty(val) {
    empty.style.display = val ? "flex" : "none";
  }

  function addDivider() {
    const d = document.createElement("div");
    d.className = "divider";
    d.innerHTML = '<div class="divider-line"></div>';
    feed.appendChild(d);
  }

  function addProcessingBubble(button) {
    showEmpty(false);

    const isMe = button === "ru";
    const langInfo = LANGUAGES[currentLang] || {};
    const indicator = isMe
      ? `<span class="spinner">◌</span> ${langInfo.indicator || "Переводю..."}`
      : `<span class="spinner">◌</span> Перевожу...`;

    const turn = document.createElement("div");
    turn.className = `turn ${isMe ? "me" : "them"}`;
    turn.innerHTML = `<div class="bubble processing">${indicator}</div>`;
    feed.appendChild(turn);
    feed.scrollTop = feed.scrollHeight;
    return turn;
  }

  function onResult(msg) {
    if (pendingBubble) {
      const bubble = pendingBubble.querySelector(".bubble");
      bubble.classList.remove("processing");

      const translation = escapeHtml(msg.translation);
      const original    = msg.original ? escapeHtml(msg.original) : "";
      const isMe        = msg.button === "ru";
      const voice       = isMe ? voiceMe : voiceOther;
      const rawText     = msg.translation;
      const ttsLang     = isMe ? currentLang.toLowerCase().split("-")[0] : "ru";

      // Кнопка ▶
      const playBtn = document.createElement("button");
      playBtn.className = "play-btn";
      playBtn.textContent = "▶";
      playBtn.addEventListener("click", e => { e.stopPropagation(); playTTS(rawText, voice, playBtn, false, ttsLang); });

      if (original) {
        bubble.innerHTML =
          `<div class="bubble-translation">${translation}</div>` +
          `<div class="bubble-original" style="display:none">${original}</div>`;
        bubble.style.cursor = "pointer";
        bubble.addEventListener("click", () => {
          const orig = bubble.querySelector(".bubble-original");
          orig.style.display = orig.style.display === "none" ? "block" : "none";
        });
      } else {
        bubble.innerHTML = `<div class="bubble-translation">${translation}</div>`;
      }

      bubble.appendChild(playBtn);
      pendingBubble = null;

      // Автопроигрывание
      if (autoplay) playTTS(rawText, voice, playBtn, false, ttsLang);
    }
    addDivider();
    feed.scrollTop = feed.scrollHeight;
    unlockButtons();
  }

  function onError(message) {
    if (pendingBubble) {
      const bubble = pendingBubble.querySelector(".bubble");
      bubble.classList.remove("processing");
      bubble.style.opacity = "0.5";
      bubble.textContent = "⚠️ " + (message || "Ошибка");
      pendingBubble = null;
    }
    unlockButtons();
  }

  function showToast(text) {
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = text;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 3000);
  }

  function lockButtons(activeBtn) {
    btnRu.disabled = true;
    btnFi.disabled = true;
    activeBtn.disabled = false;
    activeBtn.classList.add("recording");
  }

  function unlockButtons() {
    btnRu.disabled = false;
    btnFi.disabled = false;
    btnRu.classList.remove("recording");
    btnFi.classList.remove("recording");
  }

  async function startRecording(button) {
    if (recording) return;
    recording = true;
    activeButton = button;
    audioChunks = [];
    silenceCount = 0;

    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      recording = false;
      showToast("Нет доступа к микрофону: " + err.message);
      return;
    }

    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 256;
    const source = audioCtx.createMediaStreamSource(stream);
    source.connect(analyser);

    const buf = new Uint8Array(analyser.frequencyBinCount);
    vadInterval = setInterval(() => {
      analyser.getByteFrequencyData(buf);
      const rms = buf.reduce((s, v) => s + v, 0) / buf.length;
      if (rms < SILENCE_THRESHOLD) {
        silenceCount++;
        if (silenceCount >= SILENCE_FRAMES) stopRecording();
      } else {
        silenceCount = 0;
      }
    }, 33);

    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/mp4")
        ? "audio/mp4"
        : "";
    mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : {});
    recordedMime = mediaRecorder.mimeType || mimeType || "audio/webm";
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) audioChunks.push(e.data);
    };
    mediaRecorder.onstop = sendAudio;
    // Без timeslice — полный файл приходит в onstop (нужно для iOS MP4)
    mediaRecorder.start();

    lockButtons(button === "ru" ? btnRu : btnFi);

    if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred("medium");

    recordingTimeout = setTimeout(stopRecording, MAX_MS);
  }

  function stopRecording() {
    if (!recording) return;
    recording = false;

    clearTimeout(recordingTimeout);
    clearInterval(vadInterval);

    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      mediaRecorder.stop();
    }
    stream?.getTracks().forEach(t => t.stop());
    audioCtx?.close();
  }

  async function sendAudio() {
    if (!audioChunks.length) {
      unlockButtons();
      return;
    }

    const blob = new Blob(audioChunks, { type: recordedMime });
    const arrayBuf = await blob.arrayBuffer();
    const bytes = new Uint8Array(arrayBuf);

    const meta = JSON.stringify({ button: activeButton, mime: recordedMime });
    const metaBytes = new TextEncoder().encode(meta + "\n");

    const combined = new Uint8Array(metaBytes.length + bytes.length);
    combined.set(metaBytes, 0);
    combined.set(bytes, metaBytes.length);

    pendingBubble = addProcessingBubble(activeButton);

    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(combined.buffer);
    } else {
      unlockButtons();
    }
  }

  function attachPTT(btn, buttonId) {
    const start = () => startRecording(buttonId);
    const stop = () => stopRecording();

    btn.addEventListener("touchstart", (e) => { e.preventDefault(); start(); }, { passive: false });
    btn.addEventListener("touchend", (e) => { e.preventDefault(); stop(); }, { passive: false });
    btn.addEventListener("touchcancel", (e) => { e.preventDefault(); stop(); }, { passive: false });
    btn.addEventListener("mousedown", start);
    btn.addEventListener("mouseup", stop);
    btn.addEventListener("mouseleave", () => { if (recording && activeButton === buttonId) stop(); });
  }

  function escapeHtml(str) {
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  attachPTT(btnRu, "ru");
  attachPTT(btnFi, "fi");
  connectWS();

  // Запрашиваем разрешение на микрофон сразу при открытии
  navigator.mediaDevices?.getUserMedia({ audio: true })
    .then(s => s.getTracks().forEach(t => t.stop()))
    .catch(() => showToast("Разрешите доступ к микрофону в настройках"));
})();
