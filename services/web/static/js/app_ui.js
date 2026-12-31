/**
 * My Notes — UI Controller (Theme, Tilt 3D, Page Flip, Paper Trash Fold, Modals, Charts)
 */
(function () {
  "use strict";

  const reducedMotionQuery = window.matchMedia
    ? window.matchMedia("(prefers-reduced-motion: reduce)")
    : { matches: false };

  function prefersReducedMotion() {
    return Boolean(reducedMotionQuery.matches);
  }

  function isDarkActive() {
    return document.documentElement.classList.contains("dark");
  }

  function persistTheme(mode) {
    try {
      localStorage.setItem("mynotes_theme", mode);
    } catch (_e) {}
    document.cookie =
      "mynotes_theme=" + encodeURIComponent(mode) + ";path=/;max-age=31536000;SameSite=Lax";
  }

  function applyTheme(dark) {
    if (dark) {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
    window.dispatchEvent(
      new CustomEvent("mynotes:theme-change", {
        detail: { dark: Boolean(dark) },
      })
    );
    renderCategoryDonut();
  }

  function initThemeToggles() {
    const buttons = document.querySelectorAll("[data-theme-toggle]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const nextDark = !isDarkActive();
        persistTheme(nextDark ? "dark" : "light");
        applyTheme(nextDark);
      });
    });

    if (window.matchMedia) {
      const mq = window.matchMedia("(prefers-color-scheme: dark)");
      if (mq.addEventListener) {
        mq.addEventListener("change", function (ev) {
          let stored = null;
          try {
            stored = localStorage.getItem("mynotes_theme");
          } catch (_e) {}
          if (!stored || stored === "system") {
            applyTheme(ev.matches);
          }
        });
      }
    }
  }

  function initLucideIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function initTiltCards() {
    if (prefersReducedMotion()) return;
    const isCoarse = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
    if (isCoarse) return;

    const cards = document.querySelectorAll("[data-tilt-card]");
    cards.forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        const rect = card.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const relX = (e.clientX - rect.left) / rect.width - 0.5;
        const relY = (e.clientY - rect.top) / rect.height - 0.5;
        const rotY = (relX * 9).toFixed(2);
        const rotX = (-relY * 9).toFixed(2);
        card.style.transform =
          "perspective(900px) rotateX(" + rotX + "deg) rotateY(" + rotY + "deg) translateY(-2px)";
      });

      card.addEventListener("pointerleave", function () {
        card.style.transform = "";
      });
    });
  }

  function initPageFlipLinks() {
    if (prefersReducedMotion()) return;
    const main = document.getElementById("notebook-page-main");
    if (!main) return;

    document.querySelectorAll("a.nav-page-link").forEach(function (link) {
      link.addEventListener("click", function (e) {
        if (
          e.defaultPrevented ||
          e.button !== 0 ||
          e.metaKey ||
          e.ctrlKey ||
          e.shiftKey ||
          e.altKey
        ) {
          return;
        }
        const href = link.getAttribute("href");
        if (!href || href.startsWith("#") || href === window.location.pathname) return;

        e.preventDefault();
        main.classList.add("page-flip-leave");
        setTimeout(function () {
          window.location.href = href;
        }, 180);
      });
    });
  }

  function initPaperFoldTrashAnimation() {
    document.querySelectorAll("form[data-trash-animate]").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        if (prefersReducedMotion() || form.dataset.submitting === "1") return;
        e.preventDefault();
        form.dataset.submitting = "1";
        const targetCard =
          form.closest("article") || form.closest(".tx-row-card") || form.closest(".folio-card");
        if (targetCard) {
          targetCard.classList.add("paper-folding-trash");
          setTimeout(function () {
            form.submit();
          }, 360);
        } else {
          form.submit();
        }
      });
    });
  }

  function initTransactionTypeToggle() {
    const input = document.getElementById("tx_type_input");
    const buttons = document.querySelectorAll("[data-tx-toggle]");
    if (!input || !buttons.length) return;

    function updateActive(type) {
      input.value = type;
      buttons.forEach(function (btn) {
        const val = btn.getAttribute("data-tx-toggle");
        btn.classList.remove("bg-pink-500", "bg-emerald-500", "text-white", "shadow", "opacity-75");
        if (val === type) {
          btn.classList.add(type === "income" ? "bg-emerald-500" : "bg-pink-500", "text-white", "shadow");
        } else {
          btn.classList.add("opacity-75");
        }
      });
    }

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        updateActive(btn.getAttribute("data-tx-toggle") || "expense");
      });
    });
  }

  function initModals() {
    const readerModal = document.getElementById("note-reader-modal");
    if (readerModal) {
      document.querySelectorAll("[data-open-note-view]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          document.getElementById("reader-note-title").textContent = btn.dataset.noteTitle || "";
          document.getElementById("reader-note-cat").textContent = btn.dataset.noteCategory || "";
          document.getElementById("reader-note-created").textContent = btn.dataset.noteCreated || "";
          document.getElementById("reader-note-updated").textContent = btn.dataset.noteUpdated || "";
          document.getElementById("reader-note-content").textContent = btn.dataset.noteContent || "";
          readerModal.classList.remove("hidden");
          readerModal.classList.add("flex");
        });
      });

      readerModal.addEventListener("click", function (e) {
        if (e.target === readerModal) window.closeNoteReaderModal();
      });
    }

    window.closeNoteReaderModal = function () {
      if (!readerModal) return;
      readerModal.classList.add("hidden");
      readerModal.classList.remove("flex");
    };

    const permModal = document.getElementById("permanent-delete-modal");
    const permForm = document.getElementById("perm-delete-form");
    const permItem = document.getElementById("perm-modal-item");

    if (permModal && permForm) {
      document.querySelectorAll("[data-confirm-permanent]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          permForm.setAttribute("action", btn.dataset.actionUrl || "");
          if (permItem) permItem.textContent = btn.dataset.itemLabel || "";
          permModal.classList.remove("hidden");
          permModal.classList.add("flex");
        });
      });

      permModal.addEventListener("click", function (e) {
        if (e.target === permModal) window.closePermanentDeleteModal();
      });
    }

    window.closePermanentDeleteModal = function () {
      if (!permModal) return;
      permModal.classList.add("hidden");
      permModal.classList.remove("flex");
    };

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        window.closeNoteReaderModal();
        window.closePermanentDeleteModal();
      }
    });
  }

  function renderCategoryDonut() {
    const canvas = document.getElementById("category-donut-canvas");
    const dataTag = document.getElementById("finance-chart-data");
    if (!canvas || !dataTag) return;

    let parsed = null;
    try {
      parsed = JSON.parse(dataTag.textContent || "{}");
    } catch (_e) {
      return;
    }
    const items = (parsed && parsed.categories) || [];
    if (!items.length) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cssSize = 128;
    canvas.width = cssSize * dpr;
    canvas.height = cssSize * dpr;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, cssSize, cssSize);

    const cx = cssSize / 2;
    const cy = cssSize / 2;
    const outerR = 56;
    const innerR = 37;

    const total = items.reduce(function (acc, it) {
      return acc + Math.max(0, parseFloat(it.amount || "0"));
    }, 0);
    if (total <= 0) return;

    let angle = -Math.PI / 2;
    items.forEach(function (it) {
      const val = Math.max(0, parseFloat(it.amount || "0"));
      const slice = (val / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, outerR, angle, angle + slice);
      ctx.closePath();
      ctx.fillStyle = it.color || "#EC4899";
      ctx.fill();
      angle += slice;
    });

    ctx.beginPath();
    ctx.arc(cx, cy, innerR, 0, Math.PI * 2);
    ctx.fillStyle = isDarkActive() ? "#221A2D" : "#FFFFFF";
    ctx.fill();
  }

  function initToasts() {
    const toasts = document.querySelectorAll("#toast-container .toast-item");
    if (!toasts.length) return;
    setTimeout(function () {
      toasts.forEach(function (t) {
        t.style.opacity = "0";
        t.style.transform = "translateY(-8px)";
        setTimeout(function () {
          if (t.parentNode) t.remove();
        }, 320);
      });
    }, 5200);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initLucideIcons();
    initThemeToggles();
    initTiltCards();
    initPageFlipLinks();
    initPaperFoldTrashAnimation();
    initTransactionTypeToggle();
    initModals();
    renderCategoryDonut();
    initToasts();
  });
})();
