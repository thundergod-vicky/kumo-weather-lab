/* Minimal Interactive Controls & Subtle Scroll Animations for Kumo Landing Page */

(function () {
  const MOCK_VIEWS = {
    overview: {
      url: "Kumo Workspace · Overview",
      title: "Historical vs 7-Day ML Forecast (Illustrative)",
      badge: "Linear / RF / GB",
      kpis: [
        ["Avg Temp", "21.4°C", "var(--color-temp)"],
        ["Total Rain", "842 mm", "var(--color-rain)"],
        ["Humidity", "64.2%", "var(--color-humidity)"],
        ["Best R²", "0.91", "var(--color-ml)"],
      ],
      line: "M0 92 C40 80, 75 62, 115 68 C155 74, 190 42, 235 46 C280 50, 315 76, 360 58 C405 40, 440 34, 480 42",
      area: "M0 92 C40 80, 75 62, 115 68 C155 74, 190 42, 235 46 C280 50, 315 76, 360 58 C405 40, 440 34, 480 42 L480 125 L0 125 Z",
      dash: "M480 42 C525 36, 565 44, 630 48",
      band: "M480 42 L630 22 L630 78 L480 42 Z",
      color: "#2563eb",
      predColor: "#7c3aed",
      dotAY: 42,
      dotBY: 48,
    },
    temperature: {
      url: "Kumo Workspace · Temperature Analysis",
      title: "Monthly Mean & Daily Variation Trend (Illustrative)",
      badge: "°C · Anomaly Check",
      kpis: [
        ["Mean Temp", "22.1°C", "var(--color-temp)"],
        ["Peak High", "38.4°C", "var(--color-heat)"],
        ["Record Low", "7.6°C", "var(--color-cool)"],
        ["Daily Swing", "9.2°C", "var(--color-amber)"],
      ],
      line: "M0 100 C60 88, 120 40, 200 32 C280 24, 340 58, 420 50 C450 47, 465 38, 480 36",
      area: "M0 100 C60 88, 120 40, 200 32 C280 24, 340 58, 420 50 C450 47, 465 38, 480 36 L480 125 L0 125 Z",
      dash: "M480 36 C530 30, 580 38, 630 32",
      band: "M480 36 L630 18 L630 56 L480 36 Z",
      color: "#f97316",
      predColor: "#ea580c",
      dotAY: 36,
      dotBY: 32,
    },
    rainfall: {
      url: "Kumo Workspace · Rainfall Analysis",
      title: "Cumulative Precipitation & Peaks (Illustrative)",
      badge: "mm · Rainy Days",
      kpis: [
        ["Total Rain", "1,240 mm", "var(--color-rain)"],
        ["Rainy Days", "118 days", "var(--accent)"],
        ["Peak Event", "66.2 mm", "var(--color-cool)"],
        ["Dry Ratio", "68%", "var(--color-humidity)"],
      ],
      line: "M0 108 C45 104, 80 70, 125 95 C175 112, 230 28, 290 48 C345 68, 405 90, 480 76",
      area: "M0 108 C45 104, 80 70, 125 95 C175 112, 230 28, 290 48 C345 68, 405 90, 480 76 L480 125 L0 125 Z",
      dash: "M480 76 C530 62, 575 84, 630 68",
      band: "M480 76 L630 42 L630 98 L480 76 Z",
      color: "#0ea5e9",
      predColor: "#0284c7",
      dotAY: 76,
      dotBY: 68,
    },
    predictions: {
      url: "Kumo Workspace · Weather Predictions",
      title: "Recursive Multi-Step Projection (Illustrative)",
      badge: "~80% Residual Band",
      kpis: [
        ["Day 1 Est.", "19.8°C", "var(--color-ml)"],
        ["Day 7 Est.", "21.2°C", "var(--color-temp)"],
        ["Rain Est.", "14.5 mm", "var(--color-rain)"],
        ["Humidity", "62%", "var(--color-humidity)"],
      ],
      line: "M0 78 C60 66, 120 72, 180 54 C240 40, 320 64, 400 50 C435 44, 460 52, 480 56",
      area: "M0 78 C60 66, 120 72, 180 54 C240 40, 320 64, 400 50 C435 44, 460 52, 480 56 L480 125 L0 125 Z",
      dash: "M480 56 C520 46, 570 38, 630 40",
      band: "M480 56 L630 16 L630 74 L480 56 Z",
      color: "#7c3aed",
      predColor: "#2563eb",
      dotAY: 56,
      dotBY: 40,
    },
    models: {
      url: "Kumo Workspace · ML Model Evaluation",
      title: "Unseen Chronological Test Fit (Illustrative)",
      badge: "RMSE Selected",
      kpis: [
        ["Best Algo", "Linear", "var(--color-ml)"],
        ["MAE", "1.50°C", "var(--color-wind)"],
        ["RMSE", "1.85°C", "var(--accent)"],
        ["Test R²", "0.91", "var(--color-temp)"],
      ],
      line: "M0 95 C55 82, 100 50, 170 60 C235 68, 300 32, 370 46 C420 56, 450 40, 480 38",
      area: "M0 95 C55 82, 100 50, 170 60 C235 68, 300 32, 370 46 C420 56, 450 40, 480 38 L480 125 L0 125 Z",
      dash: "M480 38 C535 42, 580 32, 630 35",
      band: "M480 38 L630 24 L630 50 L480 38 Z",
      color: "#10b981",
      predColor: "#059669",
      dotAY: 38,
      dotBY: 35,
    },
  };

  function initInteractiveMockup() {
    const tabsWrap = document.getElementById("lpMockTabs");
    if (!tabsWrap) return;

    tabsWrap.querySelectorAll(".lp-mock-nav").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.mock;
        const view = MOCK_VIEWS[key];
        if (!view) return;

        tabsWrap.querySelectorAll(".lp-mock-nav").forEach((b) => b.classList.toggle("active", b === btn));

        const urlEl = document.getElementById("lpMockUrl");
        const titleEl = document.getElementById("lpMockChartTitle");
        const badgeEl = document.getElementById("lpMockBadge");
        const kpisEl = document.getElementById("lpMockKpis");
        const lineEl = document.getElementById("lpMockLine");
        const areaEl = document.getElementById("lpMockArea");
        const dashEl = document.getElementById("lpMockDash");
        const bandEl = document.getElementById("lpMockBand");
        const dotA = document.getElementById("lpMockDotA");
        const dotB = document.getElementById("lpMockDotB");

        if (urlEl) urlEl.textContent = view.url;
        if (titleEl) titleEl.textContent = view.title;
        if (badgeEl) badgeEl.textContent = view.badge;
        if (kpisEl) {
          kpisEl.innerHTML = view.kpis
            .map(([lbl, val, col]) => `<div class="lp-mock-kpi" style="border-top-color:${col};"><div class="lbl">${lbl}</div><div class="val">${val}</div></div>`)
            .join("");
        }
        if (lineEl) {
          lineEl.setAttribute("d", view.line);
          lineEl.setAttribute("stroke", view.color);
          lineEl.classList.remove("lp-draw-line");
          void lineEl.getBoundingClientRect();
          lineEl.classList.add("lp-draw-line");
        }
        if (areaEl) areaEl.setAttribute("d", view.area);
        if (dashEl) {
          dashEl.setAttribute("d", view.dash);
          dashEl.setAttribute("stroke", view.predColor);
        }
        if (bandEl) {
          bandEl.setAttribute("d", view.band);
          bandEl.setAttribute("fill", view.predColor);
        }
        if (dotA) {
          dotA.setAttribute("cy", view.dotAY);
          dotA.setAttribute("fill", view.color);
        }
        if (dotB) {
          dotB.setAttribute("cy", view.dotBY);
          dotB.setAttribute("fill", view.predColor);
        }
      });
    });
  }

  function initScrollReveals() {
    const targets = document.querySelectorAll(".lp-bento-card, .lp-step-card, .lp-algo-row, .lp-faq-item, .lp-cta-banner, .lp-stats-grid > div");
    if (!("IntersectionObserver" in window)) return;

    targets.forEach((el, idx) => {
      el.classList.add("lp-reveal");
      el.style.transitionDelay = `${Math.min(idx % 4, 3) * 55}ms`;
    });

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("lp-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );

    targets.forEach((el) => obs.observe(el));
  }

  function initStatCounters() {
    const nums = document.querySelectorAll(".lp-stat-num");
    if (!nums.length || !("IntersectionObserver" in window)) return;

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          const target = parseInt(el.textContent.trim(), 10);
          obs.unobserve(el);
          if (Number.isNaN(target) || target === 0) return;

          const start = performance.now();
          const duration = 650;
          function tick(now) {
            const p = Math.min(1, (now - start) / duration);
            const eased = 1 - Math.pow(1 - p, 3);
            el.textContent = String(Math.round(eased * target));
            if (p < 1) requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
        });
      },
      { threshold: 0.4 }
    );

    nums.forEach((n) => obs.observe(n));
  }

  function initFloatingNavbar() {
    const wrap = document.getElementById("lpNavWrap");
    const progress = document.getElementById("lpScrollProgress");
    const linksWrap = document.getElementById("lpNavLinks");
    const landing = document.getElementById("landingPage");
    if (!wrap) return;

    const sectionIds = ["lpFeatures", "lpHowItWorks", "lpML", "lpTemplate", "lpFaq"];
    const navLinks = linksWrap ? Array.from(linksWrap.querySelectorAll("a")) : [];

    function onScroll() {
      if (landing && landing.style.display === "none") return;
      const y = window.scrollY || document.documentElement.scrollTop;
      wrap.classList.toggle("scrolled", y > 48);

      if (progress) {
        const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
        const pct = Math.min(100, Math.max(0, (y / maxScroll) * 100));
        progress.style.width = `${pct.toFixed(1)}%`;
      }

      // Scroll-spy active link highlight
      let activeId = "";
      for (const id of sectionIds) {
        const sec = document.getElementById(id);
        if (!sec) continue;
        const rect = sec.getBoundingClientRect();
        if (rect.top <= 160 && rect.bottom >= 120) {
          activeId = id;
          break;
        }
      }
      navLinks.forEach((a) => {
        a.classList.toggle("active", a.getAttribute("href") === `#${activeId}`);
      });
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initFloatingNavbar();
    initInteractiveMockup();
    initScrollReveals();
    initStatCounters();
  });
})();
