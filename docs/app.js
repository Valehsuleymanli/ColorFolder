/* =========================================================================
   Qovluq Rəngləyici v2.3 — Tanıtım Veb-Saytı İnteraktiv Motion Mühərriki
   ========================================================================= */

(() => {
  "use strict";

  const PRESET_COLORS = [
    ["Al Qırmızı", "#EF4444"],
    ["Narıncı", "#F97316"],
    ["Kəhrəba", "#F59E0B"],
    ["Limon Sarısı", "#EAB308"],
    ["Yaşıl", "#22C55E"],
    ["Zümrüd", "#10B981"],
    ["Firuzəyi", "#14B8A6"],
    ["Səma Mavisi", "#06B6D4"],
    ["Klassik Mavi", "#3B82F6"],
    ["İndiqo", "#6366F1"],
    ["Bənövşəyi", "#8B5CF6"],
    ["Lavanda", "#A855F7"],
    ["Fuşya", "#D946EF"],
    ["Çəhrayı", "#EC4899"],
    ["Qızılgül", "#F43F5E"],
    ["Qəhvəyi", "#B45309"],
    ["Metalik Boz", "#64748B"],
    ["Gecə Qarası", "#1E293B"],
  ];

  const BADGES = [
    ["none", "Sadə"],
    ["star", "★ Ulduz"],
    ["heart", "♥ Ürək"],
    ["check", "✓ Tamam"],
    ["important", "! Vacib"],
    ["lock", "🔒 Şəxsi"],
    ["code", "</> Kod"],
    ["work", "💼 İş"],
    ["media", "▶ Media"],
    ["music", "♪ Musiqi"],
  ];

  const STYLE_LABELS = {
    win11: ["Windows 11 3D", "3D Qradient"],
    glossy: ["Parlaq Kristal", "Şüşə parıltısı"],
    xp: ["Retro Windows XP", "Klassik 2001 Luna"],
    flat: ["Minimal Mat", "Təmiz və düz"],
  };

  const FLYOUT_COLORS = [
    ["Al Qırmızı", "#EF4444"],
    ["Narıncı", "#F97316"],
    ["Qızılı Sarı", "#EAB308"],
    ["Yaşıl", "#22C55E"],
    ["Zümrüd", "#10B981"],
    ["Klassik Mavi", "#3B82F6"],
    ["Bənövşəyi", "#8B5CF6"],
    ["Çəhrayı", "#EC4899"],
  ];

  const DEFAULT_YELLOW = "#F5C242";

  // ---------------- Rəng Riyaziyyatı (HLS tənzimləmə) ---------------- //
  function hexToRgb(hex) {
    const clean = hex.replace("#", "").trim();
    const full = clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean;
    const n = parseInt(full, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function rgbToHex(r, g, b) {
    const cl = (v) => Math.max(0, Math.min(255, Math.round(v)));
    return (
      "#" +
      [cl(r), cl(g), cl(b)]
        .map((v) => v.toString(16).padStart(2, "0"))
        .join("")
        .toUpperCase()
    );
  }

  function adjustHex(hex, lDelta = 0, sScale = 1) {
    let [r, g, b] = hexToRgb(hex).map((v) => v / 255);
    const max = Math.max(r, g, b),
      min = Math.min(r, g, b);
    let h = 0,
      s = 0,
      l = (max + min) / 2;

    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      switch (max) {
        case r:
          h = (g - b) / d + (g < b ? 6 : 0);
          break;
        case g:
          h = (b - r) / d + 2;
          break;
        case b:
          h = (r - g) / d + 4;
          break;
      }
      h /= 6;
    }

    l = Math.max(0.04, Math.min(0.95, l + lDelta));
    s = Math.max(0, Math.min(1, s * sScale));

    const hue2rgb = (p, q, t) => {
      if (t < 0) t += 1;
      if (t > 1) t -= 1;
      if (t < 1 / 6) return p + (q - p) * 6 * t;
      if (t < 1 / 2) return q;
      if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
      return p;
    };

    let nr, ng, nb;
    if (s === 0) {
      nr = ng = nb = l;
    } else {
      const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
      const p = 2 * l - q;
      nr = hue2rgb(p, q, h + 1 / 3);
      ng = hue2rgb(p, q, h);
      nb = hue2rgb(p, q, h - 1 / 3);
    }
    return rgbToHex(nr * 255, ng * 255, nb * 255);
  }

  function getBadgeStroke(hex) {
    const [r, g, b] = hexToRgb(hex);
    const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    return lum > 0.72 ? adjustHex(hex, -0.44, 1.1) : "#FFFFFF";
  }

  // ---------------- 4-Üslublu Vektor SVG Qovluq Generatoru ---------------- //
  function buildBadgeSVG(badge, hex, dx = 0, dy = 0) {
    if (!badge || badge === "none") return "";
    const fg = getBadgeStroke(hex);
    const hole = adjustHex(hex, -0.12, 1);
    const cx = 256 + dx;
    const cy = 306 + dy;

    switch (badge) {
      case "star": {
        const pts = [];
        for (let i = 0; i < 10; i++) {
          const ang = -Math.PI / 2 + (i * Math.PI) / 5;
          const rad = i % 2 === 0 ? 70 : 30;
          pts.push(`${(cx + rad * Math.cos(ang)).toFixed(1)},${(cy + rad * Math.sin(ang)).toFixed(1)}`);
        }
        return `<polygon points="${pts.join(" ")}" fill="${fg}" opacity="0.96"/>`;
      }
      case "heart":
        return `<path d="M ${cx} ${cy + 62} L ${cx - 58} ${cy + 2} A 34 34 0 0 1 ${cx} ${cy - 24} A 34 34 0 0 1 ${cx + 58} ${cy + 2} Z" fill="${fg}" opacity="0.96"/>`;
      case "check":
        return `<circle cx="${cx}" cy="${cy}" r="64" fill="none" stroke="${fg}" stroke-width="14" opacity="0.95"/>
                <polyline points="${cx - 28},${cy + 2} ${cx - 6},${cy + 24} ${cx + 33},${cy - 20}" fill="none" stroke="${fg}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>`;
      case "important":
        return `<circle cx="${cx}" cy="${cy}" r="64" fill="none" stroke="${fg}" stroke-width="14"/>
                <rect x="${cx - 8}" y="${cy - 38}" width="16" height="48" rx="8" fill="${fg}"/>
                <circle cx="${cx}" cy="${cy + 30}" r="9" fill="${fg}"/>`;
      case "lock":
        return `<path d="M ${cx - 26} ${cy - 10} V ${cy - 32} A 26 26 0 0 1 ${cx + 26} ${cy - 32} V ${cy - 10}" fill="none" stroke="${fg}" stroke-width="14" stroke-linecap="round"/>
                <rect x="${cx - 46}" y="${cy - 12}" width="92" height="68" rx="14" fill="${fg}"/>
                <circle cx="${cx}" cy="${cy + 16}" r="9" fill="${hole}"/>
                <polygon points="${cx - 5},${cy + 20} ${cx + 5},${cy + 20} ${cx + 8},${cy + 40} ${cx - 8},${cy + 40}" fill="${hole}"/>`;
      case "code":
        return `<polyline points="${cx - 34},${cy - 34} ${cx - 68},${cy} ${cx - 34},${cy + 34}" fill="none" stroke="${fg}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
                <polyline points="${cx + 34},${cy - 34} ${cx + 68},${cy} ${cx + 34},${cy + 34}" fill="none" stroke="${fg}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
                <line x1="${cx + 14}" y1="${cy - 42}" x2="${cx - 14}" y2="${cy + 42}" stroke="${fg}" stroke-width="13" stroke-linecap="round"/>`;
      case "work":
        return `<rect x="${cx - 24}" y="${cy - 54}" width="48" height="28" rx="8" fill="none" stroke="${fg}" stroke-width="11"/>
                <rect x="${cx - 56}" y="${cy - 32}" width="112" height="80" rx="14" fill="${fg}"/>
                <line x1="${cx - 56}" y1="${cy + 4}" x2="${cx + 56}" y2="${cy + 4}" stroke="${hole}" stroke-width="7"/>
                <rect x="${cx - 12}" y="${cy - 6}" width="24" height="20" rx="4" fill="${hole}"/>`;
      case "media":
        return `<circle cx="${cx}" cy="${cy}" r="64" fill="none" stroke="${fg}" stroke-width="13"/>
                <polygon points="${cx - 18},${cy - 30} ${cx - 18},${cy + 30} ${cx + 32},${cy}" fill="${fg}"/>`;
      case "music":
        return `<ellipse cx="${cx - 33}" cy="${cy + 33}" rx="19" ry="15" fill="${fg}"/>
                <ellipse cx="${cx + 27}" cy="${cy + 23}" rx="19" ry="15" fill="${fg}"/>
                <line x1="${cx - 18}" y1="${cy + 30}" x2="${cx - 18}" y2="${cy - 42}" stroke="${fg}" stroke-width="13"/>
                <line x1="${cx + 42}" y1="${cy + 20}" x2="${cx + 42}" y2="${cy - 52}" stroke="${fg}" stroke-width="13"/>
                <polygon points="${cx - 24},${cy - 46} ${cx + 48},${cy - 58} ${cx + 48},${cy - 36} ${cx - 24},${cy - 24}" fill="${fg}"/>`;
      default:
        return "";
    }
  }

  function buildFolderSVG(hex, style = "win11", badge = "none", uid = "f") {
    if (style === "xp") {
      const outline = adjustHex(hex, -0.34, 1.18);
      const backTop = adjustHex(hex, 0.05, 1.06);
      const backBot = adjustHex(hex, -0.22, 1.12);
      const frontTL = adjustHex(hex, 0.25, 0.95);
      const frontBR = adjustHex(hex, -0.08, 1.15);
      const hiBack = adjustHex(hex, 0.28, 1);

      return `<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="${uid}_xp_b" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${backTop}"/>
            <stop offset="100%" stop-color="${backBot}"/>
          </linearGradient>
          <linearGradient id="${uid}_xp_f" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="${frontTL}"/>
            <stop offset="55%" stop-color="${hex}"/>
            <stop offset="100%" stop-color="${frontBR}"/>
          </linearGradient>
          <filter id="${uid}_xp_sh" x="-15%" y="-15%" width="135%" height="135%">
            <feDropShadow dx="8" dy="12" stdDeviation="9" flood-color="#050814" flood-opacity="0.5"/>
          </filter>
        </defs>
        <g filter="url(#${uid}_xp_sh)">
          <path d="M 44 96 L 56 84 L 178 84 L 214 122 L 434 122 L 444 132 L 444 430 L 44 430 Z"
                fill="url(#${uid}_xp_b)" stroke="${outline}" stroke-width="7" stroke-linejoin="round"/>
          <polyline points="56,92 175,92 211,130 432,130" fill="none" stroke="${hiBack}" stroke-width="4.5" opacity="0.8"/>
          <polygon points="82,138 424,134 428,214 78,214" fill="#FCFDFE" stroke="#8A9AB2" stroke-width="3.5"/>
          <line x1="106" y1="154" x2="392" y2="151" stroke="#B4C4DC" stroke-width="3.5"/>
          <line x1="106" y1="170" x2="356" y2="168" stroke="#B4C4DC" stroke-width="3.5"/>
          <path d="M 74 174 L 476 174 L 444 430 L 44 430 Z"
                fill="url(#${uid}_xp_f)" stroke="${outline}" stroke-width="7" stroke-linejoin="round"/>
          <polygon points="78,178 365,178 225,318 56,348" fill="#FFFFFF" opacity="0.18"/>
          <polyline points="52,423 79,181 468,181" fill="none" stroke="#FFFFFF" stroke-width="4.5" opacity="0.82" stroke-linejoin="round"/>
          ${buildBadgeSVG(badge, hex, 8, -2)}
        </g>
      </svg>`;
    }

    const isFlat = style === "flat";
    const isGlossy = style === "glossy";
    const backTop = adjustHex(hex, isFlat ? -0.14 : -0.09, isGlossy ? 1.15 : 1.05);
    const backBot = isFlat ? backTop : adjustHex(hex, -0.23, 1.08);
    const frontTop = adjustHex(hex, isFlat ? 0.03 : isGlossy ? 0.17 : 0.1, isGlossy ? 1.18 : 1.08);
    const frontBot = adjustHex(hex, isFlat ? -0.03 : -0.09, isGlossy ? 1.15 : 1.04);
    const darkRim = adjustHex(hex, -0.25, 1);

    return `<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="${uid}_b" x1="0" y1="0" x2="${isGlossy ? 1 : 0}" y2="1">
          <stop offset="0%" stop-color="${backTop}"/>
          <stop offset="100%" stop-color="${backBot}"/>
        </linearGradient>
        <linearGradient id="${uid}_f" x1="0" y1="0" x2="${isGlossy ? 0.45 : 0}" y2="1">
          <stop offset="0%" stop-color="${frontTop}"/>
          <stop offset="100%" stop-color="${frontBot}"/>
        </linearGradient>
        <clipPath id="${uid}_fc">
          <rect x="32" y="166" width="448" height="278" rx="36"/>
        </clipPath>
        <filter id="${uid}_sh" x="-15%" y="-15%" width="130%" height="135%">
          <feDropShadow dx="0" dy="${isFlat ? 0 : 12}" stdDeviation="${isFlat ? 0 : 12}" flood-color="#050814" flood-opacity="${isFlat ? 0 : 0.46}"/>
        </filter>
      </defs>
      <g filter="url(#${uid}_sh)">
        <path d="M 36 104 A 28 28 0 0 1 64 76 L 182 76 C 198 76 206 84 220 100 L 242 118 L 442 118 A 34 34 0 0 1 476 152 L 476 404 A 34 34 0 0 1 442 438 L 70 438 A 34 34 0 0 1 36 404 Z"
              fill="url(#${uid}_b)"/>
        ${!isFlat ? `<rect x="64" y="136" width="384" height="88" rx="16" fill="#FAFDFE" opacity="0.97"/>` : ""}
        <rect x="32" y="166" width="448" height="278" rx="36" fill="url(#${uid}_f)"/>
        <g clip-path="url(#${uid}_fc)">
          ${isGlossy ? `<polygon points="32,166 330,166 195,444 32,444" fill="#FFFFFF" opacity="0.16"/>` : ""}
          <line x1="56" y1="170" x2="456" y2="170" stroke="#FFFFFF" stroke-width="5" opacity="${isFlat ? 0.22 : 0.46}" stroke-linecap="round"/>
          <line x1="56" y1="440" x2="456" y2="440" stroke="${darkRim}" stroke-width="6" opacity="0.55" stroke-linecap="round"/>
        </g>
        ${buildBadgeSVG(badge, hex)}
      </g>
    </svg>`;
  }

  // ---------------- 1. Starfield Ulduz Fonu ---------------- //
  function initStarfield() {
    const canvas = document.getElementById("starfield");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    let w = 0,
      h = 0;
    const stars = [];

    function resize() {
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize, { passive: true });

    for (let i = 0; i < 65; i++) {
      stars.push({
        x: Math.random() * w,
        y: Math.random() * h,
        r: Math.random() * 1.7 + 0.6,
        sp: Math.random() * 0.32 + 0.08,
        ph: Math.random() * Math.PI * 2,
      });
    }

    function tick(now) {
      if (!document.hidden) {
        ctx.clearRect(0, 0, w, h);
        for (const st of stars) {
          st.y -= st.sp;
          if (st.y < -5) {
            st.y = h + 5;
            st.x = Math.random() * w;
          }
          const alpha = 0.16 + 0.34 * (0.5 + 0.5 * Math.sin(now * 0.002 + st.ph));
          ctx.fillStyle = `rgba(226, 232, 240, ${alpha.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(st.x, st.y, st.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  // ---------------- 2. Scroll Reveal & Navbar ---------------- //
  function initScrollEffects() {
    const navbar = document.getElementById("navbar");
    window.addEventListener(
      "scroll",
      () => {
        if (navbar) navbar.classList.toggle("scrolled", window.scrollY > 24);
      },
      { passive: true }
    );

    const els = document.querySelectorAll(".reveal-up, .reveal-scale");
    if (!("IntersectionObserver" in window)) {
      els.forEach((el) => el.classList.add("in-view"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("in-view");
            io.unobserve(en.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    els.forEach((el) => io.observe(el));
  }

  // ---------------- 3. Hero 3D Paralaks Tilt ---------------- //
  function initHeroParallax() {
    const stage = document.getElementById("heroTiltStage");
    if (!stage) return;
    const parent = stage.parentElement;

    parent.addEventListener("mousemove", (e) => {
      const rect = parent.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / rect.width - 0.5;
      const ny = (e.clientY - rect.top) / rect.height - 0.5;
      stage.style.transform = `rotateY(${(nx * 16).toFixed(2)}deg) rotateX(${(-ny * 16).toFixed(2)}deg)`;
    });

    parent.addEventListener("mouseleave", () => {
      stage.style.transform = "rotateY(0deg) rotateX(0deg)";
    });
  }

  // ---------------- 4. Canlı Qovluq Studiyası ---------------- //
  function initLiveStudio() {
    const mount = document.getElementById("liveSvgMount");
    const holder = document.getElementById("liveFolderHolder");
    const shock = document.getElementById("studioShockwave");
    const swatchBox = document.getElementById("studioSwatches");
    const badgeBox = document.getElementById("studioBadges");
    const styleBox = document.getElementById("studioStyles");
    const customInput = document.getElementById("customColorInput");
    const metaColor = document.getElementById("metaColorPill");
    const metaStyle = document.getElementById("metaStylePill");
    const metaBadge = document.getElementById("metaBadgePill");
    const styleHint = document.getElementById("styleHintText");
    const badgeHint = document.getElementById("badgeHintText");
    if (!mount || !swatchBox) return;

    let state = {
      hex: "#3B82F6",
      colorName: "Klassik Mavi",
      style: "win11",
      badge: "star",
    };

    // 18 rəng düyməsini qur
    PRESET_COLORS.forEach(([name, hx]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "swatch-btn" + (hx === state.hex ? " active" : "");
      btn.style.setProperty("--sw", hx);
      btn.title = `${name} (${hx})`;
      btn.dataset.hex = hx;
      btn.dataset.name = name;
      btn.addEventListener("click", () => {
        state.hex = hx;
        state.colorName = name;
        if (customInput) customInput.value = hx;
        updateStudio(true);
      });
      swatchBox.appendChild(btn);
    });

    // 10 nişan düyməsini qur
    BADGES.forEach(([key, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "badge-btn" + (key === state.badge ? " active" : "");
      btn.textContent = label;
      btn.dataset.badge = key;
      btn.addEventListener("click", () => {
        state.badge = key;
        updateStudio(true);
      });
      badgeBox.appendChild(btn);
    });

    // 4 üslub düyməsi
    styleBox.querySelectorAll(".style-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.style = btn.dataset.style;
        updateStudio(true);
      });
    });

    // Özəl rəng seçici
    if (customInput) {
      customInput.addEventListener("input", (e) => {
        state.hex = e.target.value.toUpperCase();
        const found = PRESET_COLORS.find(([, h]) => h === state.hex);
        state.colorName = found ? found[0] : "Özəl Rəng";
        updateStudio(false);
      });
      customInput.addEventListener("change", () => updateStudio(true));
    }

    function triggerPop() {
      holder.classList.remove("bounce");
      shock.classList.remove("pop");
      void holder.offsetWidth;
      holder.classList.add("bounce");
      shock.classList.add("pop");
    }

    function updateStudio(animate) {
      document.documentElement.style.setProperty("--active-color", state.hex);
      mount.innerHTML = buildFolderSVG(state.hex, state.style, state.badge, "studio_f");

      swatchBox.querySelectorAll(".swatch-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.hex === state.hex);
      });
      styleBox.querySelectorAll(".style-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.style === state.style);
      });
      badgeBox.querySelectorAll(".badge-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.badge === state.badge);
      });

      const [stTitle, stSub] = STYLE_LABELS[state.style] || STYLE_LABELS.win11;
      const bdLabel = (BADGES.find(([k]) => k === state.badge) || BADGES[0])[1];

      if (metaColor) metaColor.textContent = `${state.hex} · ${state.colorName}`;
      if (metaStyle) metaStyle.textContent = stTitle;
      if (metaBadge) metaBadge.textContent = bdLabel;
      if (styleHint) styleHint.textContent = stSub;
      if (badgeHint) badgeHint.textContent = bdLabel;

      if (animate) triggerPop();
    }

    updateStudio(false);
  }

  // ---------------- 5. İnteraktiv Sağ Klik Alt-Menyu Simulyatoru ---------------- //
  function initExplorerSimulator() {
    const sim = document.getElementById("explorerSim");
    const canvas = document.getElementById("expCanvas");
    const mainMenu = document.getElementById("simMainMenu");
    const ourRow = document.getElementById("simOurMenuRow");
    const flyout = document.getElementById("simFlyoutMenu");
    const flyoutColors = document.getElementById("simFlyoutColors");
    const cursor = document.getElementById("simCursor");
    const toast = document.getElementById("simToast");
    const toastText = document.getElementById("simToastText");
    const autoBtn = document.getElementById("simAutoBtn");
    if (!sim || !flyoutColors) return;

    const folderColors = [DEFAULT_YELLOW, DEFAULT_YELLOW, "#8B5CF6", DEFAULT_YELLOW];
    const folderBadges = ["none", "none", "music", "none"];
    let targetIdx = 1;
    let autoTimers = [];
    let autoLoopIdx = 0;
    let toastTimer = null;

    function renderSimFolders(popIdx = -1) {
      for (let i = 0; i < 4; i++) {
        const el = document.getElementById(`expIco${i}`);
        if (!el) continue;
        el.innerHTML = buildFolderSVG(folderColors[i], "win11", folderBadges[i], `simf_${i}`);
        if (i === popIdx) {
          el.classList.remove("pop");
          void el.offsetWidth;
          el.classList.add("pop");
        }
      }
      canvas.querySelectorAll(".exp-folder-item").forEach((item) => {
        item.classList.toggle("selected", Number(item.dataset.idx) === targetIdx);
      });
    }

    function showToast(msg) {
      if (toastText) toastText.textContent = msg;
      toast.classList.add("show");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => toast.classList.remove("show"), 2400);
    }

    function closeMenus() {
      mainMenu.classList.remove("open");
      flyout.classList.remove("open");
      flyoutColors.querySelectorAll(".flyout-row").forEach((r) => r.classList.remove("hl"));
    }

    function positionMenusNear(idx) {
      const baseLeft = Math.min(340, 65 + idx * 130);
      mainMenu.style.left = `${baseLeft}px`;
      flyout.style.left = `${baseLeft + 268}px`;
    }

    // Flyout daxilində rəng sətirlərini qur
    FLYOUT_COLORS.forEach(([name, hx], idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "flyout-row";
      btn.dataset.hex = hx;
      btn.dataset.name = name;
      btn.dataset.cidx = String(idx);
      btn.innerHTML = `<span class="mini-swatch" style="--sw:${hx}"></span><span>${name}</span>`;
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        stopAutoDemo();
        folderColors[targetIdx] = hx;
        renderSimFolders(targetIdx);
        closeMenus();
        showToast(`«${name}» rəngi 0.06 saniyəyə tətbiq edildi!`);
      });
      flyoutColors.appendChild(btn);
    });

    // Sıfırla düyməsi
    const resetBtn = flyout.querySelector("[data-reset='1']");
    if (resetBtn) {
      resetBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        stopAutoDemo();
        folderColors[targetIdx] = DEFAULT_YELLOW;
        renderSimFolders(targetIdx);
        closeMenus();
        showToast("Standart sarı rəngə qaytarıldı!");
      });
    }

    // İstifadəçi qovluğa klikləyəndə və ya sağ klikləyəndə
    canvas.querySelectorAll(".exp-folder-item").forEach((item) => {
      const openForItem = (e) => {
        e.preventDefault();
        e.stopPropagation();
        stopAutoDemo();
        targetIdx = Number(item.dataset.idx);
        renderSimFolders();
        positionMenusNear(targetIdx);
        mainMenu.classList.add("open");
        flyout.classList.add("open");
      };
      item.addEventListener("click", openForItem);
      item.addEventListener("contextmenu", openForItem);
    });

    ourRow.addEventListener("mouseenter", () => {
      flyout.classList.add("open");
    });

    canvas.addEventListener("click", () => {
      closeMenus();
    });

    // Avtomatik Kursor Nümayiş Dövrü
    function clearAutoTimers() {
      autoTimers.forEach((id) => clearTimeout(id));
      autoTimers = [];
    }

    function stopAutoDemo() {
      clearAutoTimers();
      cursor.style.opacity = "0";
    }

    function moveCursor(x, y) {
      cursor.style.transform = `translate3d(${x - 720}px, ${y - 340}px, 0)`;
    }

    function runAutoCycle() {
      clearAutoTimers();
      cursor.style.opacity = "1";
      targetIdx = 1;
      positionMenusNear(1);
      closeMenus();
      renderSimFolders();

      const demoPicks = [4, 5, 6, 0]; // Zümrüd, Klassik Mavi, Bənövşəyi, Al Qırmızı
      const pickIdx = demoPicks[autoLoopIdx % demoPicks.length];
      const [pickName, pickHex] = FLYOUT_COLORS[pickIdx];
      autoLoopIdx++;

      moveCursor(680, 340);

      // 1. Qovluğun üzərinə gəl və sağ kliklə
      autoTimers.push(
        setTimeout(() => moveCursor(235, 105), 250),
        setTimeout(() => {
          mainMenu.classList.add("open");
        }, 950),
        // 2. "Qovluq Rəngini Dəyiş >" sətirinə gəl -> yan qutucuq açılır
        setTimeout(() => moveCursor(330, 245), 1450),
        setTimeout(() => {
          flyout.classList.add("open");
        }, 1950),
        // 3. Yan qutucuqda rəngin üzərinə sürüş
        setTimeout(() => {
          moveCursor(565, 182 + pickIdx * 34);
          const rows = flyoutColors.querySelectorAll(".flyout-row");
          rows.forEach((r, idx) => r.classList.toggle("hl", idx === pickIdx));
        }, 2500),
        // 4. Kliklə -> dərhal rənglə!
        setTimeout(() => {
          folderColors[1] = pickHex;
          renderSimFolders(1);
          closeMenus();
          showToast(`«${pickName}» pəncərə açmadan anında tətbiq edildi!`);
          moveCursor(690, 355);
        }, 3350),
        // 5. Növbəti dövr
        setTimeout(runAutoCycle, 6300)
      );
    }

    if (autoBtn) {
      autoBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        runAutoCycle();
      });
    }

    renderSimFolders();

    if ("IntersectionObserver" in window) {
      let started = false;
      const simObserver = new IntersectionObserver(
        (entries) => {
          if (entries[0].isIntersecting && !started) {
            started = true;
            runAutoCycle();
          }
        },
        { threshold: 0.35 }
      );
      simObserver.observe(sim);
    } else {
      runAutoCycle();
    }
  }

  // ---------------- Başlat ---------------- //
  document.addEventListener("DOMContentLoaded", () => {
    initStarfield();
    initScrollEffects();
    initHeroParallax();
    initLiveStudio();
    initExplorerSimulator();
  });
})();
