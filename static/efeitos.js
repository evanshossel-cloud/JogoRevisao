// ============================================================================
// Evans Page Studio — Efeitos Interativos, Ripple, Spotlight, Magnetismo e Som
// Respeita prefers-reduced-motion, coarse pointer, document.hidden e data-effects
// ============================================================================

let audioCtx = null;

function getAudioContext() {
  if (!audioCtx && (window.AudioContext || window.webkitAudioContext)) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    audioCtx = new Ctx();
  }
  if (audioCtx && audioCtx.state === "suspended") {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

window.playSniperSound = function playSniperSound(kind = "click", enabled = true) {
  if (!enabled) return;
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    if (kind === "click") {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(240, now + 0.035);
      gain.gain.setValueAtTime(0.055, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.038);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.04);
    } else if (kind === "hit" || kind === "headshot") {
      const notes = kind === "headshot" ? [587.33, 880, 1174.66] : [523.25, 783.99];
      notes.forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        const t0 = now + i * 0.045;
        osc.frequency.setValueAtTime(freq, t0);
        gain.gain.setValueAtTime(0.075, t0);
        gain.gain.exponentialRampToValueAtTime(0.001, t0 + 0.16);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t0);
        osc.stop(t0 + 0.17);
      });
    } else if (kind === "miss") {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(195, now);
      osc.frequency.linearRampToValueAtTime(135, now + 0.14);
      gain.gain.setValueAtTime(0.055, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.15);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.16);
    } else if (kind === "hesitate") {
      [440, 349.23].forEach((freq, i) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "triangle";
        const t0 = now + i * 0.06;
        osc.frequency.setValueAtTime(freq, t0);
        gain.gain.setValueAtTime(0.065, t0);
        gain.gain.exponentialRampToValueAtTime(0.001, t0 + 0.14);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t0);
        osc.stop(t0 + 0.15);
      });
    }
  } catch (_) {}
};

window.spawnBurstParticles = function spawnBurstParticles(targetEl, isHeadshot = false) {
  const root = document.documentElement;
  if (
    matchMedia("(prefers-reduced-motion: reduce)").matches ||
    root.dataset.effects === "minimal" ||
    !targetEl
  ) {
    return;
  }
  const rect = targetEl.getBoundingClientRect();
  const cx = rect.left + rect.width / 2;
  const cy = rect.top + rect.height / 2;
  const count = isHeadshot ? 16 : 10;

  for (let i = 0; i < count; i++) {
    const dot = document.createElement("span");
    dot.className = "fx-particle";
    const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
    const dist = (isHeadshot ? 58 : 40) + Math.random() * 28;
    const dx = Math.cos(angle) * dist;
    const dy = Math.sin(angle) * dist;
    dot.style.left = `${cx}px`;
    dot.style.top = `${cy}px`;
    dot.style.setProperty("--dx", `${dx.toFixed(1)}px`);
    dot.style.setProperty("--dy", `${dy.toFixed(1)}px`);
    document.body.appendChild(dot);
    dot.addEventListener("animationend", () => dot.remove(), { once: true });
  }
};

window.initEvansEffects = function initEvansEffects(root = document) {
  const host = root === document ? document.documentElement : root;
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  const fine = matchMedia("(hover:hover) and (pointer:fine)");
  const disposers = [];

  const mode = () => host.dataset.effects || document.documentElement.dataset.effects || "full";
  const enabled = () => !mq.matches && mode() !== "minimal";
  const full = () => enabled() && mode() === "full" && fine.matches;

  const listen = (el, event, fn, opts) => {
    el.addEventListener(event, fn, opts);
    disposers.push(() => el.removeEventListener(event, fn, opts));
  };

  // Sticky glass header state on scroll
  const topbar = document.querySelector(".topbar");
  if (topbar) {
    const onScroll = () => {
      topbar.classList.toggle("scrolled", window.scrollY > 10);
    };
    listen(window, "scroll", onScroll, { passive: true });
    onScroll();
  }

  // Pause continuous ambient animations when tab is hidden
  const onVis = () => {
    document.documentElement.classList.toggle("page-hidden", document.hidden);
  };
  listen(document, "visibilitychange", onVis);

  // Event delegation for Ripple + Press Physics on buttons
  listen(document, "pointerdown", (e) => {
    const btn = e.target.closest(".btn, .opt-btn, .tab-link, .subj-pill, .chip-action, .icon-btn, .user-pill, .user-choice-card, .fb-repeat-btn");
    if (!btn) return;

    if (enabled()) {
      const rect = btn.getBoundingClientRect();
      const size = Math.max(rect.width, rect.height) * 1.15;
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.width = `${size}px`;
      ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
      btn.appendChild(ripple);
      ripple.addEventListener("animationend", () => ripple.remove(), { once: true });
    }
  });

  // Delegated Spotlight & Magnetic Hover so dynamic cards/buttons work automatically
  let activeMagnet = null;
  let activeSpot = null;

  listen(
    document,
    "pointermove",
    (e) => {
      if (!enabled() || !fine.matches) return;

      const spot = e.target.closest("[data-spotlight]");
      if (spot) {
        const r = spot.getBoundingClientRect();
        spot.style.setProperty("--mx", `${(e.clientX - r.left).toFixed(1)}px`);
        spot.style.setProperty("--my", `${(e.clientY - r.top).toFixed(1)}px`);
        activeSpot = spot;
      } else if (activeSpot) {
        activeSpot = null;
      }

      const mag = e.target.closest("[data-magnetic]");
      if (mag && full() && !mag.disabled) {
        const r = mag.getBoundingClientRect();
        const tx = (e.clientX - r.left - r.width / 2) * 0.16;
        const ty = (e.clientY - r.top - r.height / 2) * 0.24;
        mag.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0)`;
        activeMagnet = mag;
      } else if (activeMagnet) {
        activeMagnet.style.transform = "";
        activeMagnet = null;
      }
    },
    { passive: true }
  );

  const clearTransforms = () => {
    if (activeMagnet) {
      activeMagnet.style.transform = "";
      activeMagnet = null;
    }
  };
  listen(mq, "change", clearTransforms);
  listen(fine, "change", clearTransforms);

  return () => {
    disposers.forEach((fn) => fn());
    clearTransforms();
  };
};
