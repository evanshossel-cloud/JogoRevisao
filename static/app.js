// ============================================================================
// Sniper de Lacunas — Câmara dos Deputados
// 4 Abas Limpas · Revisão Diária Neurocientífica + Configurável · Efeitos Evans
// ============================================================================

const state = {
  activeSubject: "ricd",
  activeTab: "hoje",
  dashboard: null,
  soundEnabled: true,
  selectedPreset: "neuro_optimal",

  // Estado da Arena Ativa
  inArena: false,
  mode: "daily",
  requeueErrors: true,
  queue: [],
  currentIndex: 0,
  answeredCurrent: false,
  lastAnswerWasCorrect: false,
  lastReviewResult: null,
  cardStartMs: 0,
  combo: 0,
  maxSessionCombo: 0,
  firstTryCount: 0,
  firstTryHits: 0,
  seenInSession: new Set(),
  sessionXp: 0,
  sessionUnlocked: [],
  hardcoreMode: false,
  revealedOptionsForCurrent: false,

  shotTimerId: null,
  sprintTimerId: null,
  sprintSecondsLeft: 60,
  sprintNetScore: 0,
  lastSessionParams: null,
};

const BOX_LABELS = {
  0: "Pergunta Nova",
  1: "Volta em 1 dia",
  2: "Nível 2",
  3: "Nível 3",
  4: "Nível 4",
  5: "Bem Fixada",
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function normalizeAnswer(s) {
  return String(s ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^\w/%.,+-]+/g, " ")
    .trim();
}

function formatShortDate(iso) {
  if (!iso) return "--";
  const parts = iso.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0].slice(2)}` : iso;
}

let toastTimer = null;
function showToast(msg, duration = 3200) {
  const el = $("#app-toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.hidden = true;
  }, duration);
}

function getSavedDeviceUser() {
  try {
    const u = (localStorage.getItem("sniper-user") || "").trim().toLowerCase();
    if (u === "evans" || u === "carla") return u;
  } catch (_) {}
  return "";
}

function saveDeviceUser(uid) {
  try { localStorage.setItem("sniper-user", uid); } catch (_) {}
  try {
    document.cookie = `sniper_user=${encodeURIComponent(uid)}; path=/; max-age=31536000; SameSite=Lax`;
  } catch (_) {}
}

function buildAuthHeaders(extra = {}) {
  const headers = { ...extra };
  const u = getSavedDeviceUser();
  if (u) headers["X-Sniper-User"] = u;
  return headers;
}

async function apiGet(url) {
  const r = await fetch(url, {
    cache: "no-store",
    headers: buildAuthHeaders(),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

async function apiPost(url, body = {}) {
  const r = await fetch(url, {
    method: "POST",
    headers: buildAuthHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

async function fireBrowserAlert(title, body) {
  sfx("headshot");
  if ("Notification" in window) {
    try {
      if (Notification.permission === "default") {
        await Notification.requestPermission();
      }
      if (Notification.permission === "granted") {
        new Notification(title, { body, icon: "/logo-camara.png" });
        return true;
      }
    } catch (_) {}
  }
  return false;
}

function sfx(kind) {
  if (window.playSniperSound) {
    window.playSniperSound(kind, state.soundEnabled);
  }
}

// ---------------- Tema / Paleta / Efeitos (Evans Page Studio) ----------------
function applyVisualConfig({ theme, palette, effects, sound_fx }) {
  const root = document.documentElement;
  if (theme === "dark" || theme === "light") {
    root.dataset.theme = theme;
    const meta = $("#meta-theme-color");
    if (meta) meta.content = theme === "dark" ? "#06070d" : "#eef0f5";
    try { localStorage.setItem("evans-theme", theme); } catch (_) {}
  }
  if (palette) {
    root.dataset.palette = palette;
    try { localStorage.setItem("evans-palette", palette); } catch (_) {}
  }
  if (effects) {
    root.dataset.effects = effects;
    try { localStorage.setItem("evans-effects", effects); } catch (_) {}
  }
  if (typeof sound_fx === "boolean") {
    state.soundEnabled = sound_fx;
  }
}

// ---------------- Navegação por Abas Limpas ----------------
function switchTab(tabId) {
  state.activeTab = tabId;
  if (state.inArena) {
    clearTimers();
    state.inArena = false;
  }
  $("#main-topbar").hidden = false;
  $("#view-arena").hidden = true;
  $("#view-summary").hidden = true;

  for (const name of ["hoje", "trilha", "desempenho", "config"]) {
    const panel = $(`#tab-${name}`);
    if (panel) panel.hidden = name !== tabId;
  }

  $$("[data-tab]").forEach((btn) => {
    const active = btn.dataset.tab === tabId;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });

  $$("[data-tab-mobile]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tabMobile === tabId);
  });

  closeMobileDrawer();
  window.scrollTo({ top: 0, behavior: "instant" });
}

function closeMobileDrawer() {
  const drawer = $("#mobile-drawer");
  const btn = $("#btn-mobile-menu");
  if (drawer && !drawer.hidden) {
    drawer.hidden = true;
    btn?.setAttribute("aria-expanded", "false");
  }
}

// ---------------- Renderização do Painel em 4 Abas ----------------
async function refreshDashboard(syncVisualFromDb = false) {
  const d = await apiGet("/api/dashboard");
  state.dashboard = d;

  if (syncVisualFromDb && d.ui_config) {
    // Respeita tema salvo no localStorage se já houver, senão usa do banco
    let savedTheme = null;
    try { savedTheme = localStorage.getItem("evans-theme"); } catch (_) {}
    applyVisualConfig({
      theme: savedTheme || d.ui_config.theme || "light",
      palette: d.ui_config.palette || "original",
      effects: d.ui_config.effects || "full",
      sound_fx: d.ui_config.sound_fx,
    });
  }

  renderTopNav(d);
  renderTabHoje(d);
  renderTabTrilha(d);
  renderTabDesempenho(d);
  populateConfigTab(d);
}

function renderTopNav(d) {
  const rPlan = d.subjects.ricd.daily_plan?.total ?? d.subjects.ricd.due_today;
  const fPlan = d.subjects.fala_ia.daily_plan?.total ?? d.subjects.fala_ia.due_today;
  $("#pill-count-ricd").textContent = rPlan;
  $("#pill-count-fala").textContent = fPlan;
  if (d.subjects.licitacoes && $("#pill-count-licitacoes")) {
    const lPlan = d.subjects.licitacoes.daily_plan?.total ?? d.subjects.licitacoes.due_today;
    $("#pill-count-licitacoes").textContent = lPlan;
  }

  const uName = d.active_user?.name || "Evans";
  const uId = d.active_user?.id || "evans";
  const nameEl = $("#active-user-name");
  if (nameEl) nameEl.textContent = uName;
  const nameMobEl = $("#active-user-name-mobile");
  if (nameMobEl) nameMobEl.textContent = uName;

  $$("[data-pick-user]").forEach((card) => {
    card.classList.toggle("active", card.dataset.pickUser === uId);
  });

  if (d.needs_user_selection) {
    const uDlg = $("#user-dialog");
    if (uDlg && !uDlg.open) uDlg.showModal();
  }

  $$("[data-subject]").forEach((el) => {
    el.classList.toggle("active", el.dataset.subject === state.activeSubject);
  });
  $$("[data-subject-mobile]").forEach((el) => {
    el.classList.toggle("active", el.dataset.subjectMobile === state.activeSubject);
  });
}

function renderTabHoje(d) {
  const s = d.subjects[state.activeSubject];
  const plan = s.daily_plan || {
    reconsolidation: 0,
    spaced_interleaved: 0,
    new_encoding: 0,
    total: 0,
    estimated_minutes: 5,
  };

  $(".brand-tag").textContent = formatShortDate(d.exam_date);
  const uPref = $("#hoje-user-prefix");
  if (uPref) uPref.textContent = d.active_user?.name || "Evans";
  $("#hoje-countdown").textContent = `${d.days_remaining} dias até ${formatShortDate(d.exam_date)}`;
  $("#hoje-est-time").textContent = plan.total > 0 ? `~${plan.estimated_minutes} min` : "Em dia";
  $("#hoje-streak").textContent = `${d.streak_days} ${d.streak_days === 1 ? "dia" : "dias"}`;

  $("#hoje-subtitle").innerHTML =
    plan.total > 0
      ? `Já separamos automaticamente seu treino de <strong>${escapeHtml(s.short_label)}</strong>: primeiro reforça o que você errou, depois relembra na hora certa assuntos misturados e traz perguntas novas dos seus PDFs.`
      : `Treino diário de <strong>${escapeHtml(s.short_label)}</strong> concluído hoje! Você pode fazer uma rodada extra, brincar no Desafio 60s ou escolher uma aula na aba Trilha.`;

  $("#btn-daily-label").textContent =
    plan.total > 0
      ? `Iniciar Revisão de Hoje (${plan.total})`
      : "Fazer Rodada Extra de Reforço";

  $("#hoje-blind-count").textContent = s.blind_spots;
  $("#hoje-done-ratio").textContent = `${s.reviewed_today} / ${d.daily_goal_per_subject}`;
  $("#hoje-coverage").textContent = `${s.coverage_pct}%`;
  $("#hoje-rank").textContent = `Nv. ${d.rank.badge} · ${d.rank.title}`;

  $("#hoje-total-items").textContent = `${plan.total} PERGUNTAS`;
  $("#phase-1-count").textContent = `${plan.reconsolidation} itens`;
  $("#phase-2-count").textContent = `${plan.spaced_interleaved} itens`;
  $("#phase-3-count").textContent = `${plan.new_encoding} itens`;

  const stepsStr = (d.srs_config?.steps_days || [1, 3, 7, 14, 21]).join(" → ");
  $("#hoje-formula-label").textContent = `Acertou → volta em ${stepsStr} dias`;
}

function renderTabTrilha(d) {
  const s = d.subjects[state.activeSubject];
  $("#trilha-title").textContent = `Trilha — ${s.short_label}`;

  const catWrap = $("#category-list");
  catWrap.innerHTML = "";
  for (const c of s.categories) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cat-pill-btn";
    btn.textContent = `${c.category} · ${c.seen}/${c.total}`;
    btn.addEventListener("click", () => {
      sfx("click");
      startSession({
        subject: state.activeSubject,
        mode: "practice",
        category: c.category,
        limit: 20,
        label: `Alvo: ${c.category}`,
      });
    });
    catWrap.appendChild(btn);
  }

  const grid = $("#modules-grid");
  grid.innerHTML = "";
  s.modules.forEach((m, idx) => {
    const covPct = m.total > 0 ? Math.round((m.seen / m.total) * 100) : 0;
    const num = String(idx + 1).padStart(2, "0");
    const tile = document.createElement("div");
    tile.className = "card mod-tile";
    tile.setAttribute("data-spotlight", "");
    tile.innerHTML = `
      <div>
        <div class="mod-top">
          <span class="mod-idx mono">${num}</span>
          <div class="mod-name">${escapeHtml(m.module)}</div>
        </div>
        <div class="progress-rail" style="margin-top: 14px;">
          <div class="progress-fill" style="width: ${covPct}%"></div>
        </div>
      </div>
      <div class="mod-bottom">
        <span class="mod-meta">
          Vistos <strong>${m.seen}/${m.total}</strong> · Fixados <strong>${m.mastery_pct}%</strong>
          ${m.due > 0 ? ` · <span class="accent-txt">${m.due} hoje</span>` : ""}
        </span>
        <button type="button" class="btn ghost sm btn-play-mod">Treinar →</button>
      </div>
    `;
    tile.querySelector(".btn-play-mod").addEventListener("click", () => {
      sfx("click");
      startSession({
        subject: state.activeSubject,
        mode: "practice",
        module: m.module,
        limit: 22,
        label: m.module,
      });
    });
    grid.appendChild(tile);
  });
}

function renderTabDesempenho(d) {
  const s = d.subjects[state.activeSubject];
  $("#perf-rank-badge").textContent = d.rank.badge;
  $("#perf-rank-title").textContent = d.rank.title;
  $("#perf-xp-line").textContent =
    d.rank.xp_to_next > 0
      ? `${d.rank.xp} XP acumulados · Faltam ${d.rank.xp_to_next} XP para ${d.rank.next_title}`
      : `${d.rank.xp} XP acumulados · Patente Máxima alcançada!`;
  $("#perf-xp-bar").style.width = `${d.rank.progress_pct}%`;

  $("#perf-streak").textContent = `${d.streak_days}d`;
  $("#perf-shields").textContent = d.recess_shields;
  $("#perf-combo").textContent = `${d.best_combo}x`;
  $("#perf-sprint").textContent = d.best_sprint_score;

  $("#perf-subj-tag").textContent = `DESEMPENHO · ${s.short_label.toUpperCase()}`;
  $("#perf-subj-name").textContent = s.label;
  $("#perf-seen").textContent = `${s.seen_cards} / ${s.total_cards}`;
  $("#perf-mature").textContent = `${s.mature_cards} (${s.retention_pct}%)`;
  $("#perf-acc").textContent = s.total_reviews > 0 ? `${s.accuracy_pct}%` : "--";
  $("#perf-blind").textContent = s.blind_spots;

  const fWrap = $("#forecast-bars");
  fWrap.innerHTML = "";
  const maxDue = Math.max(5, ...s.forecast_7d.map((x) => x.due));
  s.forecast_7d.forEach((item, idx) => {
    const h = Math.max(8, Math.round((item.due / maxDue) * 86));
    const lbl = idx === 0 ? "Hoje" : idx === 1 ? "Amanhã" : `${item.date.slice(8, 10)}/${item.date.slice(5, 7)}`;
    const col = document.createElement("div");
    col.className = "f-col";
    col.innerHTML = `
      <span class="mono">${item.due}</span>
      <div class="f-bar" style="height:${h}px"></div>
      <span class="mono" style="color:var(--muted);font-size:11px">${lbl}</span>
    `;
    fWrap.appendChild(col);
  });

  const achWrap = $("#achievements-strip");
  achWrap.innerHTML = "";
  for (const a of d.achievements) {
    const el = document.createElement("div");
    el.className = `ach-item ${a.unlocked ? "unlocked" : ""}`;
    el.innerHTML = `
      <span class="ach-ico" aria-hidden="true">${a.icon}</span>
      <div>
        <strong>${escapeHtml(a.title)}</strong>
        <small>${escapeHtml(a.desc)}</small>
      </div>
    `;
    achWrap.appendChild(el);
  }
}

function populateConfigTab(d) {
  const srs = d.srs_config || {};
  state.selectedPreset = srs.preset || "neuro_optimal";
  $$(".preset-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.preset === state.selectedPreset);
  });

  $("#inp-srs-steps").value = (srs.steps_days || [1, 3, 7, 14, 21]).join(", ");
  $("#inp-exam-date").value = d.exam_date || "2027-01-17";
  $("#inp-daily-goal").value = d.daily_goal_per_subject || 25;
  $("#inp-new-per-day").value = srs.new_cards_per_day || 15;
  $("#inp-interleave").checked = Boolean(srs.interleave_topics ?? true);
  $("#inp-requeue").checked = Boolean(srs.requeue_errors ?? true);
  $("#inp-compress").checked = Boolean(srs.compress_to_exam ?? true);

  $("#inp-alerts-enabled").checked = Boolean(d.alerts_enabled);
  const times = d.alert_times || [];
  $("#inp-time-1").value = times[0] || "09:00";
  $("#inp-time-2").value = times[1] || "19:30";
  $("#inp-time-3").value = times[2] || "";

  const root = document.documentElement;
  $("#sel-palette").value = root.dataset.palette || d.ui_config?.palette || "original";
  $("#sel-effects").value = root.dataset.effects || d.ui_config?.effects || "full";
  $("#inp-sound-fx").checked = Boolean(state.soundEnabled);
}

// ---------------- Arena Sniper de Lacunas ----------------
async function startSession({ subject, mode = "daily", module = "", category = "", limit = 25, label = "" }) {
  state.lastSessionParams = { subject, mode, module, category, limit, label };
  const qs = new URLSearchParams({ subject, mode, limit: String(limit) });
  if (module) qs.set("module", module);
  if (category) qs.set("category", category);

  let data = await apiGet(`/api/session?${qs.toString()}`);

  if (mode === "daily" && (!data.cards || data.cards.length === 0)) {
    const fbQs = new URLSearchParams({ subject, mode: "practice", limit: "20" });
    data = await apiGet(`/api/session?${fbQs.toString()}`);
    label = "Reforço Extra";
  }

  if (!data.cards || data.cards.length === 0) {
    if (mode === "blind_spots") {
      showToast("🛡️ Você ainda não tem nenhum erro pendente nesta matéria! Parabéns!");
    } else if (mode === "new_boost") {
      showToast("🎉 Você já viu todas as perguntas inéditas desta matéria!");
    } else {
      showToast("Nenhuma pergunta encontrada para este filtro.");
    }
    return;
  }

  clearTimers();
  state.inArena = true;
  state.mode = mode;
  state.requeueErrors = data.requeue_errors !== false;
  state.queue = data.cards;
  state.currentIndex = 0;
  state.combo = 0;
  state.maxSessionCombo = 0;
  state.firstTryCount = 0;
  state.firstTryHits = 0;
  state.seenInSession = new Set();
  state.sessionXp = 0;
  state.sessionUnlocked = [];
  state.sprintSecondsLeft = 60;
  state.sprintNetScore = 0;

  // Foco total: esconde a topbar e as 4 abas durante a sessão!
  $("#main-topbar").hidden = true;
  for (const name of ["hoje", "trilha", "desempenho", "config"]) {
    $(`#tab-${name}`).hidden = true;
  }
  $("#view-summary").hidden = true;
  $("#view-arena").hidden = false;
  window.scrollTo({ top: 0, behavior: "instant" });

  if (mode === "sprint") {
    startSprintCountdown();
  }
  renderCurrentCard(label);
}

function clearTimers() {
  if (state.shotTimerId) {
    clearInterval(state.shotTimerId);
    state.shotTimerId = null;
  }
  if (state.sprintTimerId) {
    clearInterval(state.sprintTimerId);
    state.sprintTimerId = null;
  }
}

function startSprintCountdown() {
  const badge = $("#arena-timer-badge");
  badge.textContent = `⏱️ ${state.sprintSecondsLeft}s`;
  state.sprintTimerId = setInterval(async () => {
    state.sprintSecondsLeft -= 1;
    badge.textContent = `⏱️ ${Math.max(0, state.sprintSecondsLeft)}s`;
    if (state.sprintSecondsLeft <= 0) {
      clearTimers();
      await finishSession(true);
    }
  }, 1000);
}

function startShotTimer() {
  if (state.mode === "sprint") return;
  if (state.shotTimerId) clearInterval(state.shotTimerId);
  const badge = $("#arena-timer-badge");
  state.shotTimerId = setInterval(() => {
    if (state.answeredCurrent) return;
    const elapsed = (performance.now() - state.cardStartMs) / 1000;
    badge.textContent = `${elapsed <= 4.5 ? "⚡" : "⏱️"} ${elapsed.toFixed(1)}s`;
  }, 100);
}

function renderCurrentCard(customLabel = "") {
  if (state.currentIndex >= state.queue.length) {
    finishSession(false);
    return;
  }

  const card = state.queue[state.currentIndex];
  state.answeredCurrent = false;
  state.lastAnswerWasCorrect = false;
  state.lastReviewResult = null;
  state.revealedOptionsForCurrent = false;
  state.cardStartMs = performance.now();

  const curStr = String(state.currentIndex + 1).padStart(2, "0");
  const totStr = String(state.queue.length).padStart(2, "0");
  $("#arena-counter").textContent = `${curStr} / ${totStr}`;
  $("#arena-phase-label").textContent = card._extraTodayOnly
    ? "🔁 Revisão extra de hoje (não altera sua agenda)"
    : card._requeued
      ? "🔄 Tentando de novo para fixar"
      : (card.neuro_phase || customLabel || "Treino de Perguntas");

  const pct = Math.round((state.currentIndex / state.queue.length) * 100);
  $("#arena-progress-bar").style.width = `${pct}%`;
  $("#arena-combo-badge").textContent = `🔥 ${state.combo}x`;

  $("#card-module").textContent = card.module;
  $("#card-category").textContent = card.category;
  $("#card-hot").hidden = !card.is_hot_update;
  $("#card-blind").hidden = card._extraTodayOnly
    ? !card.is_blind_spot
    : !(card.is_blind_spot || card._requeued);
  $("#card-box").textContent = card._extraTodayOnly
    ? "Extra Hoje"
    : card._requeued
      ? "Re-teste"
      : (BOX_LABELS[card.box] || "Novo");

  const parts = card.prompt.split("{{lacuna}}");
  const promptEl = $("#card-prompt");
  if (parts.length >= 2) {
    promptEl.innerHTML =
      escapeHtml(parts[0]) +
      `<span class="lacuna-slot" id="lacuna-slot">🎯 ?????????</span>` +
      escapeHtml(parts.slice(1).join("{{lacuna}}"));
  } else {
    promptEl.innerHTML = escapeHtml(card.prompt) + ` <span class="lacuna-slot" id="lacuna-slot">🎯 ?????????</span>`;
  }

  const grid = $("#options-grid");
  grid.innerHTML = "";
  card.options.forEach((opt, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "opt-btn";
    btn.setAttribute("data-spotlight", "");
    btn.dataset.option = opt;
    btn.innerHTML = `
      <span class="opt-key">${idx + 1}</span>
      <span class="opt-txt">${escapeHtml(opt)}</span>
    `;
    btn.addEventListener("click", () => submitAnswer(opt, false));
    grid.appendChild(btn);
  });

  const showHc = state.hardcoreMode && state.mode !== "sprint";
  grid.hidden = showHc;
  $("#hardcore-form").hidden = !showHc;
  if (showHc) {
    const inp = $("#hardcore-input");
    inp.value = "";
    setTimeout(() => inp.focus(), 20);
  }

  $("#feedback-panel").hidden = true;
  startShotTimer();
}

async function submitAnswer(chosenText, viaHardcoreTyping = false) {
  if (state.answeredCurrent) return;
  state.answeredCurrent = true;

  const responseMs = Math.round(performance.now() - state.cardStartMs);
  const card = state.queue[state.currentIndex];

  const isCorrect = viaHardcoreTyping
    ? normalizeAnswer(chosenText).length > 0 && normalizeAnswer(chosenText) === normalizeAnswer(card.answer)
    : chosenText === card.answer;
  state.lastAnswerWasCorrect = isCorrect;

  const isFast = isCorrect && responseMs <= 4500;

  if (!state.seenInSession.has(card.id)) {
    state.seenInSession.add(card.id);
    state.firstTryCount += 1;
    if (isCorrect) state.firstTryHits += 1;
  }

  if (isCorrect) {
    state.combo += 1;
    state.maxSessionCombo = Math.max(state.maxSessionCombo, state.combo);
    state.sprintNetScore += 1;
    sfx(isFast ? "headshot" : "hit");
  } else {
    state.combo = 0;
    sfx("miss");
    const studyCard = $("#sniper-card");
    studyCard.classList.remove("shake");
    void studyCard.offsetWidth;
    studyCard.classList.add("shake");
  }

  const slot = $("#lacuna-slot");
  if (slot) {
    slot.textContent = card.answer;
    slot.classList.add(isCorrect ? "filled-ok" : "filled-err");
    if (isCorrect && window.spawnBurstParticles) {
      window.spawnBurstParticles(slot, isFast);
    }
  }

  const grid = $("#options-grid");
  grid.hidden = false;
  $("#hardcore-form").hidden = true;
  for (const btn of grid.querySelectorAll(".opt-btn")) {
    btn.disabled = true;
    if (btn.dataset.option === card.answer) {
      btn.classList.add("correct");
    } else if (!viaHardcoreTyping && btn.dataset.option === chosenText && !isCorrect) {
      btn.classList.add("wrong");
    }
  }

  if (!isCorrect && state.mode !== "sprint" && (state.requeueErrors || card._extraTodayOnly)) {
    const clone = {
      ...card,
      options: [...card.options].sort(() => Math.random() - 0.5),
      _requeued: true,
      _extraTodayOnly: Boolean(card._extraTodayOnly),
    };
    const pos = Math.min(state.queue.length, state.currentIndex + 4);
    state.queue.splice(pos, 0, clone);
    const curStr = String(state.currentIndex + 1).padStart(2, "0");
    const totStr = String(state.queue.length).padStart(2, "0");
    $("#arena-counter").textContent = `${curStr} / ${totStr}`;
  }

  // Se for repetição extra pedida pelo usuário ("Rever ainda hoje"), NÃO altera banco, estatísticas nem data de revisão!
  if (card._extraTodayOnly) {
    state.lastReviewResult = {
      correct: isCorrect,
      next_interval_days: card._keptIntervalDays || 1,
      next_due_date: card._keptDueDate || card.due_date,
      xp_earned: 0,
    };
    $("#arena-combo-badge").textContent = `🔥 ${state.combo}x`;

    const fbBanner = $("#feedback-banner");
    fbBanner.className = `fb-bar ${isCorrect ? "ok" : "err"}`;
    const keptDateTxt = state.lastReviewResult.next_due_date
      ? ` (${formatShortDate(state.lastReviewResult.next_due_date)})`
      : "";
    $("#fb-status").textContent = isCorrect
      ? `✓ Revisão extra concluída! · Sua data agendada continua intacta${keptDateTxt}`
      : `❌ Resposta certa: ${card.answer} · Volta daqui a pouco hoje (sem mudar sua agenda)`;
    $("#fb-xp").textContent = "EXTRA HOJE";
    $("#fb-explanation").textContent = card.explanation;

    const ref = card.source_ref ? `${card.source_ref} · ` : "";
    $("#fb-source-text").textContent = `${ref}pág. ${card.source_page}`;

    const btnRep = $("#btn-repeat-today");
    btnRep.hidden = !isCorrect;
    btnRep.disabled = false;
    btnRep.innerHTML = `🔁 Rever ainda hoje <kbd class="mono">R</kbd>`;

    const btnHes = $("#btn-mark-hesitated");
    btnHes.hidden = !isCorrect;
    btnHes.disabled = false;
    btnHes.classList.remove("marked-warn");
    btnHes.innerHTML = `🤔 Chutei / Fiquei na dúvida <kbd class="mono">D</kbd>`;

    $("#feedback-panel").hidden = false;
    return;
  }

  const res = await apiPost("/api/review", {
    card_id: card.id,
    correct: isCorrect,
    hesitated: false,
    response_ms: responseMs,
    mode: state.mode,
    combo: state.combo,
    hardcore_typed: viaHardcoreTyping && !state.revealedOptionsForCurrent,
    is_requeue: Boolean(card._requeued),
  });

  state.lastReviewResult = res;
  state.sessionXp += res.xp_earned || 0;
  if (res.newly_unlocked?.length) {
    state.sessionUnlocked.push(...res.newly_unlocked);
    showToast(`🏆 Conquista: ${res.newly_unlocked.map((a) => a.title).join(", ")}!`);
  }

  $("#arena-combo-badge").textContent = `🔥 ${state.combo}x`;

  if (state.mode === "sprint") {
    setTimeout(() => {
      if (state.inArena && state.mode === "sprint") nextCard();
    }, isCorrect ? 380 : 880);
    return;
  }

  if (!isCorrect) {
    $("#card-blind").hidden = false;
  }

  const fbBanner = $("#feedback-banner");
  fbBanner.className = `fb-bar ${isCorrect ? "ok" : "err"}`;

  let headline = isCorrect ? "🎯 Acertou em Cheio!" : `❌ Resposta certa: ${card.answer}`;
  if (isCorrect && card._requeued) headline = "✓ Boa! Agora você acertou!";
  if (isCorrect && res.is_headshot) headline = "⚡ Resposta Rápida (< 4,5s)!";
  if (isCorrect && res.rescued_blind_spot) headline = "🧠 Você Dominou um Erro Antigo!";

  const diasLbl = res.next_interval_days === 1 ? "amanhã" : `em ${res.next_interval_days} dias`;
  const nextTxt = isCorrect
    ? `Volta ${diasLbl} (${formatShortDate(res.next_due_date)})`
    : (state.requeueErrors
        ? "Volta ainda neste treino + amanhã e vai aparecer mais vezes"
        : "Volta amanhã e vai aparecer mais vezes até fixar");

  $("#fb-status").textContent = `${headline} · ${nextTxt}`;
  $("#fb-xp").textContent = `+${res.xp_earned} XP`;
  $("#fb-explanation").textContent = card.explanation;

  const ref = card.source_ref ? `${card.source_ref} · ` : "";
  $("#fb-source-text").textContent = `${ref}pág. ${card.source_page}`;

  const btnRep = $("#btn-repeat-today");
  btnRep.hidden = !isCorrect;
  btnRep.disabled = false;
  btnRep.innerHTML = `🔁 Rever ainda hoje <kbd class="mono">R</kbd>`;

  const btnHes = $("#btn-mark-hesitated");
  btnHes.hidden = !isCorrect;
  btnHes.disabled = false;
  btnHes.classList.remove("marked-warn");
  btnHes.innerHTML = `🤔 Chutei / Fiquei na dúvida <kbd class="mono">D</kbd>`;

  $("#feedback-panel").hidden = false;
}

function repeatCurrentCardTodayOnly() {
  if (!state.answeredCurrent || !state.lastAnswerWasCorrect || state.mode === "sprint") return;
  const btnRep = $("#btn-repeat-today");
  if (!btnRep || btnRep.disabled || btnRep.hidden) return;

  sfx("click");
  const card = state.queue[state.currentIndex];
  const clone = {
    ...card,
    options: [...card.options].sort(() => Math.random() - 0.5),
    _requeued: true,
    _extraTodayOnly: true,
    _keptIntervalDays: state.lastReviewResult?.next_interval_days || 1,
    _keptDueDate: state.lastReviewResult?.next_due_date || card.due_date,
  };
  const pos = Math.min(state.queue.length, state.currentIndex + 4);
  state.queue.splice(pos, 0, clone);

  const curStr = String(state.currentIndex + 1).padStart(2, "0");
  const totStr = String(state.queue.length).padStart(2, "0");
  $("#arena-counter").textContent = `${curStr} / ${totStr}`;

  btnRep.disabled = true;
  btnRep.textContent = "✓ Volta ainda hoje";
  showToast("🔁 Vai aparecer mais uma vez no treino de hoje (sem alterar a lógica nem sua agenda)!");
}

async function markCurrentAsHesitated() {
  if (!state.answeredCurrent) return;
  if (!state.lastReviewResult?.correct) {
    showToast("🔄 Como você errou, essa pergunta já entrou automaticamente em repetição máxima!");
    return;
  }
  const btnHes = $("#btn-mark-hesitated");
  if (btnHes.disabled) return;

  sfx("hesitate");
  const card = state.queue[state.currentIndex];
  btnHes.disabled = true;

  const res = await apiPost("/api/hesitate", {
    card_id: card.id,
  });

  // Reinsere ainda no treino de hoje p/ o usuário acertar sem chutar
  if (state.mode !== "sprint" && state.requeueErrors && !card._hesitateRequeued) {
    card._hesitateRequeued = true;
    const clone = {
      ...card,
      options: [...card.options].sort(() => Math.random() - 0.5),
      _requeued: true,
      _hesitateRequeued: false,
      is_blind_spot: true,
    };
    const pos = Math.min(state.queue.length, state.currentIndex + 4);
    state.queue.splice(pos, 0, clone);
    const curStr = String(state.currentIndex + 1).padStart(2, "0");
    const totStr = String(state.queue.length).padStart(2, "0");
    $("#arena-counter").textContent = `${curStr} / ${totStr}`;
  }

  state.combo = 0;
  $("#arena-combo-badge").textContent = `🔥 0x`;
  $("#card-blind").hidden = false;
  $("#card-box").textContent = "Volta em 1 dia";

  const fbBanner = $("#feedback-banner");
  fbBanner.className = "fb-bar warn";

  const dLbl = res.next_interval_days === 1 ? "amanhã" : `em ${res.next_interval_days} dias`;
  const extraToday = state.requeueErrors ? "ainda neste treino + " : "";
  $("#fb-status").textContent = `🤔 Anotado como Chute/Dúvida! · Volta ${extraToday}${dLbl} (${formatShortDate(res.next_due_date)}) e vai aparecer mais vezes`;

  btnHes.classList.add("marked-warn");
  btnHes.textContent = "✓ Vai repetir mais vezes";
  showToast("🤔 Marcada como chute/dúvida: volta ainda hoje, amanhã e com intervalos mais curtos!");
}

function nextCard() {
  if (!state.answeredCurrent && state.mode !== "sprint") return;
  sfx("click");
  state.currentIndex += 1;
  if (state.mode === "sprint" && state.currentIndex >= state.queue.length) {
    state.queue.sort(() => Math.random() - 0.5);
    state.currentIndex = 0;
  }
  renderCurrentCard();
}

async function finishSession(fromSprintTimeout = false) {
  clearTimers();
  state.inArena = false;

  if (state.mode === "sprint") {
    const sp = await apiPost("/api/sprint_finish", { score: state.sprintNetScore });
    state.sessionXp += sp.bonus_xp || 0;
    if (sp.newly_unlocked?.length) state.sessionUnlocked.push(...sp.newly_unlocked);
  }

  $("#view-arena").hidden = true;
  $("#main-topbar").hidden = false;
  $("#view-summary").hidden = false;

  const total = Math.max(1, state.firstTryCount);
  const acc = Math.round((state.firstTryHits / total) * 100);

  $("#sum-title").textContent =
    state.mode === "sprint" ? `Sprint 60s — ${state.sprintNetScore} Acertos!` : "Revisão Concluída!";
  $("#sum-sub").textContent = fromSprintTimeout
    ? "Velocidade de evocação registrada no seu histórico local."
    : "Seus intervalos espaçados rumo a 17/01/2027 foram atualizados.";

  $("#sum-hits").textContent = `${state.firstTryHits}/${state.firstTryCount}`;
  $("#sum-acc").textContent = `${acc}%`;
  $("#sum-xp").textContent = `+${state.sessionXp}`;
  $("#sum-combo").textContent = `${state.maxSessionCombo}x`;

  const unl = $("#sum-unlocked-box");
  if (state.sessionUnlocked.length > 0) {
    unl.hidden = false;
    unl.textContent = "🏆 Desbloqueado: " + state.sessionUnlocked.map((u) => `${u.icon} ${u.title}`).join(" · ");
  } else {
    unl.hidden = true;
  }

  await refreshDashboard(false);
}

async function exitArenaToHome() {
  sfx("click");
  await refreshDashboard(false);
  switchTab(state.activeTab || "hoje");
}

// ---------------- Visualizador PDF.js de Precisão (Página + Trecho Grifado) ----------------
let pdfJsModulePromise = null;
const pdfDocCache = new Map();

const pdfState = {
  pdfName: "",
  doc: null,
  totalPages: 1,
  currentPage: 1,
  targetPage: 1,
  targetRect: null,
  zoomFactor: 1.0,
  renderTask: null,
  requestToken: 0,
};

async function loadPdfJsLib() {
  if (!pdfJsModulePromise) {
    pdfJsModulePromise = import("/vendor/pdfjs/pdf.min.mjs").then((mod) => {
      mod.GlobalWorkerOptions.workerSrc = "/vendor/pdfjs/pdf.worker.min.mjs";
      return mod;
    });
  }
  return pdfJsModulePromise;
}

async function getCachedPdfDoc(pdfName) {
  if (pdfDocCache.has(pdfName)) {
    return pdfDocCache.get(pdfName);
  }
  const pdfjsLib = await loadPdfJsLib();
  const url = `/materiais/${encodeURIComponent(pdfName)}`;
  const task = pdfjsLib.getDocument({
    url,
    disableAutoFetch: false,
    disableStream: false,
  });
  const docPromise = task.promise;
  pdfDocCache.set(pdfName, docPromise);
  try {
    return await docPromise;
  } catch (err) {
    pdfDocCache.delete(pdfName);
    throw err;
  }
}

function scrollToHighlightedSpot({ animatePulse = true, smooth = false } = {}) {
  const scrollEl = $("#pdf-scroll-viewport");
  const hl = $("#pdf-highlight-box");
  const stage = $("#pdf-page-stage");
  if (!scrollEl || !hl || hl.hidden || !stage) return;

  const boxTop = stage.offsetTop + hl.offsetTop;
  const boxCenter = boxTop + hl.offsetHeight / 2;
  const targetScroll = Math.max(0, boxCenter - scrollEl.clientHeight * 0.42);
  if (smooth) {
    scrollEl.scrollTo({ top: targetScroll, behavior: "smooth" });
  } else {
    scrollEl.scrollTop = targetScroll;
  }

  if (animatePulse) {
    hl.classList.remove("pulse-spot");
    void hl.offsetWidth;
    hl.classList.add("pulse-spot");
  }
}

async function renderPdfViewerPage({ autoCenterSpot = false } = {}) {
  const doc = pdfState.doc;
  if (!doc) return;

  const myToken = ++pdfState.requestToken;
  if (pdfState.renderTask) {
    try { pdfState.renderTask.cancel(); } catch (_) {}
    pdfState.renderTask = null;
  }

  const pageNum = Math.max(1, Math.min(pdfState.totalPages, pdfState.currentPage));
  pdfState.currentPage = pageNum;

  $("#pdf-title").textContent = `📖 ${pdfState.pdfName} — Pág. ${pageNum} de ${pdfState.totalPages}`;
  $("#pdf-page-indicator").textContent = `Pág. ${pageNum} / ${pdfState.totalPages}`;
  $("#btn-pdf-prev").disabled = pageNum <= 1;
  $("#btn-pdf-next").disabled = pageNum >= pdfState.totalPages;

  const extUrl = `/materiais/${encodeURIComponent(pdfState.pdfName)}?p=${pageNum}&t=${myToken}#page=${pageNum}`;
  $("#pdf-external-link").href = extUrl;

  const page = await doc.getPage(pageNum);
  if (myToken !== pdfState.requestToken) return;

  const scrollEl = $("#pdf-scroll-viewport");
  const unscaled = page.getViewport({ scale: 1 });
  const availWidth = Math.max(300, (scrollEl?.clientWidth || 860) - 36);
  const fitScale = Math.min(1.55, availWidth / unscaled.width);
  const cssScale = Math.max(0.55, Math.min(2.8, fitScale * pdfState.zoomFactor));
  const viewport = page.getViewport({ scale: cssScale });

  const dpr = Math.min(2.25, window.devicePixelRatio || 1);
  const canvas = $("#pdf-canvas");
  const ctx = canvas.getContext("2d", { alpha: false });

  canvas.width = Math.floor(viewport.width * dpr);
  canvas.height = Math.floor(viewport.height * dpr);
  canvas.style.width = `${Math.floor(viewport.width)}px`;
  canvas.style.height = `${Math.floor(viewport.height)}px`;

  const renderTask = page.render({
    canvasContext: ctx,
    viewport,
    transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : null,
  });
  pdfState.renderTask = renderTask;

  try {
    await renderTask.promise;
  } catch (err) {
    if (err?.name === "RenderingCancelledException") return;
    throw err;
  }
  if (myToken !== pdfState.requestToken) return;

  $("#pdf-loading-state").hidden = true;
  $("#pdf-page-stage").hidden = false;

  const hl = $("#pdf-highlight-box");
  if (pageNum === pdfState.targetPage && Array.isArray(pdfState.targetRect) && pdfState.targetRect.length === 4) {
    const [x0, y0, x1, y1] = pdfState.targetRect;
    hl.style.left = `${(x0 * 100).toFixed(2)}%`;
    hl.style.top = `${(y0 * 100).toFixed(2)}%`;
    hl.style.width = `${(Math.max(0.08, x1 - x0) * 100).toFixed(2)}%`;
    hl.style.height = `${(Math.max(0.022, y1 - y0) * 100).toFixed(2)}%`;
    hl.classList.toggle("badge-bottom", y0 < 0.048);
    hl.hidden = false;
    if (autoCenterSpot) {
      requestAnimationFrame(() => {
        scrollToHighlightedSpot({ animatePulse: true, smooth: false });
        setTimeout(() => {
          if (myToken === pdfState.requestToken) {
            scrollToHighlightedSpot({ animatePulse: false, smooth: false });
          }
        }, 70);
      });
    }
  } else {
    hl.hidden = true;
    if (autoCenterSpot && scrollEl) {
      scrollEl.scrollTop = 0;
    }
  }
}

async function openCurrentCardPdf() {
  const card = state.queue[state.currentIndex];
  if (!card?.source_pdf) return;
  sfx("click");

  const page = Number(card.source_page) || 1;
  const extUrl = `/materiais/${encodeURIComponent(card.source_pdf)}?cid=${encodeURIComponent(card.id)}&p=${page}#page=${page}`;

  $("#pdf-title").textContent = `📖 ${card.source_pdf} — Pág. ${page}`;
  $("#pdf-external-link").href = extUrl;

  const snipBar = $("#pdf-snippet-bar");
  if (card.source_snippet) {
    snipBar.textContent = `📍 Localizado na pág. ${page}: “${card.source_snippet}”`;
    snipBar.hidden = false;
  } else {
    snipBar.hidden = true;
  }

  $("#pdf-fallback-wrap").hidden = true;
  $("#pdf-fallback-wrap").innerHTML = "";
  $("#pdf-page-stage").hidden = true;
  $("#pdf-highlight-box").hidden = true;
  $("#pdf-loading-state").hidden = false;
  const scrollEl = $("#pdf-scroll-viewport");
  if (scrollEl) scrollEl.scrollTop = 0;

  const dlg = $("#pdf-dialog");
  if (!dlg.open) dlg.showModal();

  try {
    const doc = await getCachedPdfDoc(card.source_pdf);
    pdfState.pdfName = card.source_pdf;
    pdfState.doc = doc;
    pdfState.totalPages = doc.numPages || 1;
    pdfState.targetPage = Math.max(1, Math.min(pdfState.totalPages, page));
    pdfState.currentPage = pdfState.targetPage;
    pdfState.targetRect = card.source_rect || null;
    pdfState.zoomFactor = 1.0;

    await renderPdfViewerPage({ autoCenterSpot: true });
  } catch (err) {
    console.error("Fallback iframe PDF:", err);
    $("#pdf-loading-state").hidden = true;
    const fb = $("#pdf-fallback-wrap");
    fb.hidden = false;
    fb.innerHTML = `<iframe title="Página exata do PDF original" class="pdf-frame" src="${extUrl}"></iframe>`;
  }
}

function setupDialogFallbacks() {
  for (const sel of ["#pdf-dialog", "#user-dialog"]) {
    const dlg = $(sel);
    if (!dlg) continue;
    dlg.addEventListener("close", () => {
      dlg.returnValue = "";
    });
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e) => {
        const r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      dlg.addEventListener("pointerdown", (e) => { pressedOutside = outside(e); });
      dlg.addEventListener("pointerup", (e) => { if (pressedOutside && outside(e)) dlg.close(); });
    }
  }
}

// ---------------- Inicialização e Eventos ----------------
document.addEventListener("DOMContentLoaded", async () => {
  if (window.initEvansEffects) {
    window.initEvansEffects(document);
  }
  setupDialogFallbacks();
  await refreshDashboard(true);

  // Logo / Home
  $("#btn-brand-home").addEventListener("click", () => {
    sfx("click");
    switchTab("hoje");
  });

  // Abas Desktop e Mobile
  $$("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx("click");
      switchTab(btn.dataset.tab);
    });
  });
  $$("[data-tab-mobile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx("click");
      switchTab(btn.dataset.tabMobile);
    });
  });

  // Switcher das 2 Matérias
  const setSubject = (subj) => {
    sfx("click");
    state.activeSubject = subj;
    renderTopNav(state.dashboard);
    renderTabHoje(state.dashboard);
    renderTabTrilha(state.dashboard);
    renderTabDesempenho(state.dashboard);
    closeMobileDrawer();
  };
  $$("[data-subject]").forEach((b) => b.addEventListener("click", () => setSubject(b.dataset.subject)));
  $$("[data-subject-mobile]").forEach((b) => b.addEventListener("click", () => setSubject(b.dataset.subjectMobile)));

  // Botão rápido de Tema Claro/Escuro
  $("#btn-quick-theme").addEventListener("click", () => {
    sfx("click");
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyVisualConfig({ theme: next });
    apiPost("/api/settings", { ui_theme: next }).catch(() => {});
  });

  // Menu Mobile acessível
  $("#btn-mobile-menu").addEventListener("click", () => {
    const drawer = $("#mobile-drawer");
    const open = drawer.hidden;
    drawer.hidden = !open;
    $("#btn-mobile-menu").setAttribute("aria-expanded", open ? "true" : "false");
  });

  // Ações da Aba 01 Hoje
  $("#btn-start-daily").addEventListener("click", () => {
    sfx("click");
    startSession({
      subject: state.activeSubject,
      mode: "daily",
      limit: state.dashboard?.daily_goal_per_subject || 25,
    });
  });
  $("#btn-start-sprint").addEventListener("click", () => {
    sfx("click");
    startSession({ subject: state.activeSubject, mode: "sprint", limit: 60 });
  });
  $("#btn-start-blind").addEventListener("click", () => {
    sfx("click");
    startSession({ subject: state.activeSubject, mode: "blind_spots", limit: 25 });
  });
  $("#btn-jump-srs-config").addEventListener("click", () => {
    sfx("click");
    switchTab("config");
  });

  // Ação extra na Aba 02 Trilha
  $("#btn-trilha-boost").addEventListener("click", () => {
    sfx("click");
    startSession({ subject: state.activeSubject, mode: "new_boost", limit: 15 });
  });

  // Controles da Aba 04 Revisão & Alertas
  $$(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sfx("click");
      const pid = btn.dataset.preset;
      state.selectedPreset = pid;
      $$(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === pid));

      const cat = state.dashboard?.srs_config?.presets_catalog?.[pid];
      if (cat) {
        $("#inp-srs-steps").value = cat.steps.join(", ");
        $("#inp-daily-goal").value = cat.daily_limit;
        $("#inp-new-per-day").value = cat.new_per_day;
        $("#inp-interleave").checked = cat.interleave;
        $("#inp-requeue").checked = cat.requeue_errors;
        $("#inp-compress").checked = cat.compress_to_exam;
      }
    });
  });

  $("#inp-srs-steps").addEventListener("input", () => {
    state.selectedPreset = "custom";
    $$(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === "custom"));
  });

  // Preview imediato da Paleta e Efeitos Evans Studio ao trocar select
  $("#sel-palette").addEventListener("change", (e) => {
    applyVisualConfig({ palette: e.target.value });
  });
  $("#sel-effects").addEventListener("change", (e) => {
    applyVisualConfig({ effects: e.target.value });
  });
  $("#inp-sound-fx").addEventListener("change", (e) => {
    state.soundEnabled = e.target.checked;
    if (state.soundEnabled) sfx("click");
  });

  $("#btn-test-alert").addEventListener("click", async () => {
    sfx("click");
    const res = await apiPost("/api/test_alert");
    if (res.cloud_mode && res.summary) {
      const notified = await fireBrowserAlert(res.summary.title, res.summary.body);
      showToast(
        notified
          ? "🔔 Notificação disparada no seu navegador!"
          : `🔔 ${res.summary.title} — ${res.summary.body}`,
        5200
      );
    } else {
      showToast(res.message || "Alerta enviado ao Windows!");
    }
  });

  $("#btn-sync-pdfs").addEventListener("click", async () => {
    sfx("click");
    const btn = $("#btn-sync-pdfs");
    btn.disabled = true;
    btn.textContent = "⏳ Verificando pasta Materiais...";
    try {
      const res = await apiPost("/api/sync_materiais");
      await refreshDashboard(false);
      showToast(res.sync?.message || "Sincronizado!");
    } finally {
      btn.disabled = false;
      btn.textContent = "🔄 Ler Novos PDFs da Pasta Materiais";
    }
  });

  $("#settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    sfx("hit");
    const times = [$("#inp-time-1").value, $("#inp-time-2").value, $("#inp-time-3").value].filter(Boolean);
    const palette = $("#sel-palette").value;
    const effects = $("#sel-effects").value;
    const soundFx = $("#inp-sound-fx").checked;

    applyVisualConfig({ palette, effects, sound_fx: soundFx });

    const res = await apiPost("/api/settings", {
      srs_preset: state.selectedPreset,
      srs_steps: $("#inp-srs-steps").value,
      exam_date: $("#inp-exam-date").value,
      daily_goal_per_subject: Number($("#inp-daily-goal").value),
      new_cards_per_day: Number($("#inp-new-per-day").value),
      interleave_topics: $("#inp-interleave").checked,
      requeue_errors: $("#inp-requeue").checked,
      compress_to_exam: $("#inp-compress").checked,
      alerts_enabled: $("#inp-alerts-enabled").checked,
      alert_times: times,
      ui_palette: palette,
      ui_theme: document.documentElement.dataset.theme || "light",
      ui_effects: effects,
      sound_fx: soundFx,
    });

    state.dashboard = res.dashboard;
    renderTopNav(res.dashboard);
    renderTabHoje(res.dashboard);
    renderTabTrilha(res.dashboard);
    renderTabDesempenho(res.dashboard);
    showToast("✓ Protocolo de revisão espaçada e alertas atualizados!");
  });

  // Controles da Arena
  $("#btn-exit-arena").addEventListener("click", exitArenaToHome);
  $("#btn-next-card").addEventListener("click", nextCard);
  $("#btn-repeat-today").addEventListener("click", repeatCurrentCardTodayOnly);
  $("#btn-mark-hesitated").addEventListener("click", markCurrentAsHesitated);
  $("#btn-open-pdf").addEventListener("click", openCurrentCardPdf);

  // Controles do Visualizador PDF.js de Precisão
  $("#btn-pdf-prev")?.addEventListener("click", () => {
    if (pdfState.currentPage > 1) {
      sfx("click");
      pdfState.currentPage -= 1;
      renderPdfViewerPage({ autoCenterSpot: pdfState.currentPage === pdfState.targetPage });
    }
  });
  $("#btn-pdf-next")?.addEventListener("click", () => {
    if (pdfState.currentPage < pdfState.totalPages) {
      sfx("click");
      pdfState.currentPage += 1;
      renderPdfViewerPage({ autoCenterSpot: pdfState.currentPage === pdfState.targetPage });
    }
  });
  $("#btn-pdf-focus-spot")?.addEventListener("click", async () => {
    sfx("click");
    if (pdfState.currentPage !== pdfState.targetPage) {
      pdfState.currentPage = pdfState.targetPage;
      await renderPdfViewerPage({ autoCenterSpot: true });
    } else {
      scrollToHighlightedSpot({ animatePulse: true, smooth: true });
    }
  });
  $("#btn-pdf-zoom-in")?.addEventListener("click", () => {
    sfx("click");
    pdfState.zoomFactor = Math.min(2.2, +(pdfState.zoomFactor + 0.2).toFixed(2));
    renderPdfViewerPage({ autoCenterSpot: pdfState.currentPage === pdfState.targetPage });
  });
  $("#btn-pdf-zoom-out")?.addEventListener("click", () => {
    sfx("click");
    pdfState.zoomFactor = Math.max(0.6, +(pdfState.zoomFactor - 0.2).toFixed(2));
    renderPdfViewerPage({ autoCenterSpot: pdfState.currentPage === pdfState.targetPage });
  });

  // Troca de Perfil de Usuário (Evans / Carla)
  const openUserModal = () => {
    sfx("click");
    closeMobileDrawer();
    $("#user-dialog")?.showModal();
  };
  $("#btn-switch-user")?.addEventListener("click", openUserModal);
  $("#btn-switch-user-mobile")?.addEventListener("click", openUserModal);

  $$("[data-pick-user]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      sfx("hit");
      const uid = btn.dataset.pickUser;
      saveDeviceUser(uid);
      const res = await apiPost("/api/switch_user", { user_id: uid });
      state.dashboard = res.dashboard;
      if (res.dashboard.ui_config) {
        applyVisualConfig({
          theme: res.dashboard.ui_config.theme || "light",
          palette: res.dashboard.ui_config.palette || "original",
          effects: res.dashboard.ui_config.effects || "full",
          sound_fx: res.dashboard.ui_config.sound_fx,
        });
      }
      renderTopNav(res.dashboard);
      renderTabHoje(res.dashboard);
      renderTabTrilha(res.dashboard);
      renderTabDesempenho(res.dashboard);
      populateConfigTab(res.dashboard);
      $("#user-dialog")?.close();
      showToast(`👤 Perfil ativo neste dispositivo: ${res.dashboard.active_user.name}`);
    });
  });

  // Vigia discreto de horário p/ disparar alerta no navegador quando a aba estiver aberta online
  let lastFiredAlertMinute = "";
  setInterval(() => {
    const d = state.dashboard;
    if (!d?.alerts_enabled || !Array.isArray(d.alert_times)) return;
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    const key = `${now.toISOString().slice(0, 10)}_${hhmm}`;
    if (key !== lastFiredAlertMinute && d.alert_times.includes(hhmm)) {
      lastFiredAlertMinute = key;
      const rTot = d.subjects?.ricd?.daily_plan?.total || 0;
      const fTot = d.subjects?.fala_ia?.daily_plan?.total || 0;
      const lTot = d.subjects?.licitacoes?.daily_plan?.total || 0;
      const title = `🎯 Hora da Revisão (${d.active_user?.name || "Sniper"})`;
      const body = `Treino pronto: ${rTot} de Regimento Interno, ${fTot} de Fala & IA e ${lTot} de Licitação e Contratos!`;
      fireBrowserAlert(title, body);
      showToast(`${title} — ${body}`, 6500);
    }
  }, 30000);

  $("#btn-toggle-hardcore").addEventListener("click", () => {
    sfx("click");
    state.hardcoreMode = !state.hardcoreMode;
    $("#btn-toggle-hardcore").textContent = state.hardcoreMode ? "🦅 Digitar (+40%)" : "🎯 4 Alvos";
    if (!state.answeredCurrent && state.mode !== "sprint") {
      $("#options-grid").hidden = state.hardcoreMode;
      $("#hardcore-form").hidden = !state.hardcoreMode;
      if (state.hardcoreMode) $("#hardcore-input").focus();
    }
  });

  $("#btn-reveal-opts").addEventListener("click", () => {
    sfx("click");
    state.revealedOptionsForCurrent = true;
    $("#hardcore-form").hidden = true;
    $("#options-grid").hidden = false;
  });

  $("#hardcore-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const val = $("#hardcore-input").value.trim();
    if (val) submitAnswer(val, true);
  });

  $("#btn-sum-dashboard").addEventListener("click", () => {
    sfx("click");
    switchTab("hoje");
  });
  $("#btn-sum-again").addEventListener("click", () => {
    sfx("click");
    if (state.lastSessionParams) startSession(state.lastSessionParams);
  });

  // Atalhos de Teclado
  document.addEventListener("keydown", (e) => {
    if ($("#pdf-dialog").open) {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        $("#btn-pdf-prev")?.click();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        $("#btn-pdf-next")?.click();
      } else if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        $("#btn-pdf-zoom-in")?.click();
      } else if (e.key === "-") {
        e.preventDefault();
        $("#btn-pdf-zoom-out")?.click();
      }
      return;
    }
    if ($("#user-dialog")?.open) return;

    if (e.key === "Escape" && !$("#mobile-drawer").hidden) {
      closeMobileDrawer();
      return;
    }

    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
      if (e.key === "Escape" && state.inArena) {
        e.preventDefault();
        exitArenaToHome();
      }
      return;
    }

    if (!state.inArena && state.activeTab === "hoje" && $("#view-summary").hidden) {
      if (e.key === "Enter") {
        e.preventDefault();
        $("#btn-start-daily").click();
      }
      return;
    }

    if (state.inArena) {
      if (e.key === "Escape") {
        e.preventDefault();
        exitArenaToHome();
        return;
      }
      if (!state.answeredCurrent) {
        if (["1", "2", "3", "4"].includes(e.key) && !$("#options-grid").hidden) {
          e.preventDefault();
          const idx = Number(e.key) - 1;
          const card = state.queue[state.currentIndex];
          if (card?.options[idx] !== undefined) {
            submitAnswer(card.options[idx], false);
          }
        }
      } else if (state.mode !== "sprint") {
        if (e.key === " " || e.key === "Enter" || e.key === "ArrowRight") {
          e.preventDefault();
          nextCard();
        } else if (e.key.toLowerCase() === "r") {
          e.preventDefault();
          repeatCurrentCardTodayOnly();
        } else if (e.key.toLowerCase() === "d") {
          e.preventDefault();
          markCurrentAsHesitated();
        } else if (e.key.toLowerCase() === "p") {
          e.preventDefault();
          openCurrentCardPdf();
        }
      }
    }
  });
});
