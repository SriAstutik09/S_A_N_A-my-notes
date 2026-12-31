/**
 * My Notes — Procedural Three.js 3D Engine (Lazy-loaded, Responsive, Light/Dark Sync, SVG Fallback)
 *
 * Scenes:
 *  1. "notebook"       (Login & Register): Floating 3D spiral notebook following cursor/touch with flipping page
 *  2. "notes_header"   (Notes Header)    : Floating 3D ruled paper & fountain pen writing gently
 *  3. "finance_header" (Finance Header)  : Spinning 3D piggy bank & golden coins
 */
(function () {
  "use strict";

  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reducedMotion) {
    // Hormati prefers-reduced-motion: biarkan SVG fallback tetap tampil tanpa animasi WebGL
    return;
  }

  function supportsWebGL() {
    try {
      const c = document.createElement("canvas");
      return Boolean(
        window.WebGLRenderingContext &&
          (c.getContext("webgl2") || c.getContext("webgl") || c.getContext("experimental-webgl"))
      );
    } catch (_e) {
      return false;
    }
  }

  if (!supportsWebGL()) {
    // WebGL tidak tersedia -> SVG pengganti tetap tampil otomatis
    return;
  }

  let threePromise = null;
  function loadThreeModule(url) {
    if (!threePromise) {
      const resolvedUrl = new URL(url, window.location.origin).href;
      threePromise = import(resolvedUrl);
    }
    return threePromise;
  }

  function getPalette(isDark) {
    if (isDark) {
      return {
        coverPrimary: 0xf472b6,
        coverSecondary: 0xc084fc,
        paper: 0x312542,
        pageFlip: 0x3d2e52,
        redMargin: 0xf87171,
        ringMetal: 0xe9d5ff,
        goldCoin: 0xfbbf24,
        goldEdge: 0xf59e0b,
        piggyBody: 0xf472b6,
        piggyAccent: 0xfbcfe8,
        ambientIntensity: 1.05,
        keyLightColor: 0xf9a8d4,
        fillLightColor: 0xc084fc,
      };
    }
    return {
      coverPrimary: 0xec4899,
      coverSecondary: 0xa855f7,
      paper: 0xfff9fc,
      pageFlip: 0xffffff,
      redMargin: 0xef4444,
      ringMetal: 0xf472b6,
      goldCoin: 0xfbbf24,
      goldEdge: 0xd97706,
      piggyBody: 0xf472b6,
      piggyAccent: 0xfce7f3,
      ambientIntensity: 1.35,
      keyLightColor: 0xffffff,
      fillLightColor: 0xfbcfe8,
    };
  }

  function buildNotebookScene(THREE, group, segs, mats) {
    // Sampul belakang & depan buku catatan
    const backCover = new THREE.Mesh(new THREE.BoxGeometry(1.75, 2.25, 0.08), mats.coverSecondary);
    backCover.position.set(0, 0, -0.14);
    group.add(backCover);

    const paperBlock = new THREE.Mesh(new THREE.BoxGeometry(1.66, 2.14, 0.18), mats.paper);
    paperBlock.position.set(0.03, 0, -0.01);
    group.add(paperBlock);

    const frontCover = new THREE.Mesh(new THREE.BoxGeometry(1.75, 2.25, 0.07), mats.coverPrimary);
    frontCover.position.set(-0.02, 0, 0.12);
    frontCover.rotation.y = -0.32;
    group.add(frontCover);

    // Garis margin merah pada lembar kertas buku
    const redMargin = new THREE.Mesh(new THREE.BoxGeometry(0.03, 2.1, 0.01), mats.redMargin);
    redMargin.position.set(-0.52, 0, 0.09);
    group.add(redMargin);

    // Pita pembatas buku merah menjuntai
    const ribbon = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.45, 0.02), mats.redMargin);
    ribbon.position.set(0.45, -1.12, 0.02);
    ribbon.rotation.z = 0.08;
    group.add(ribbon);

    // Cincin binder spiral di punggung kiri buku
    const ringCount = segs < 20 ? 4 : 6;
    for (let i = 0; i < ringCount; i++) {
      const y = -0.82 + (i * 1.64) / (ringCount - 1);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.026, 10, segs), mats.ringMetal);
      ring.position.set(-0.86, y, 0.02);
      ring.rotation.y = Math.PI / 2;
      group.add(ring);
    }

    // Halaman yang bergerak membalik otomatis (berporos di punggung kiri)
    const pagePivot = new THREE.Group();
    pagePivot.position.set(-0.78, 0, 0.095);
    const flippingPage = new THREE.Mesh(new THREE.BoxGeometry(1.56, 2.08, 0.015), mats.pageFlip);
    flippingPage.position.set(0.78, 0, 0);
    pagePivot.add(flippingPage);
    group.add(pagePivot);

    return function animateNotebook(t, pointer) {
      group.position.y = Math.sin(t * 1.7) * 0.1;
      const targetRotY = 0.25 + pointer.x * 0.55 + Math.sin(t * 0.8) * 0.12;
      const targetRotX = -0.12 + pointer.y * 0.35 + Math.cos(t * 1.1) * 0.06;
      group.rotation.y += (targetRotY - group.rotation.y) * 0.08;
      group.rotation.x += (targetRotX - group.rotation.x) * 0.08;

      // Animasi lembar halaman membalik halus
      const flipWave = (Math.sin(t * 1.55) + 1) * 0.5;
      pagePivot.rotation.y = -0.08 - flipWave * 1.25;
    };
  }

  function buildNotesHeaderScene(THREE, group, segs, mats) {
    // Lembar kertas melayang
    const sheetGroup = new THREE.Group();
    const sheet = new THREE.Mesh(new THREE.BoxGeometry(1.55, 1.95, 0.05), mats.paper);
    sheetGroup.add(sheet);

    const marginLine = new THREE.Mesh(new THREE.BoxGeometry(0.03, 1.9, 0.06), mats.redMargin);
    marginLine.position.set(-0.48, 0, 0);
    sheetGroup.add(marginLine);

    for (let i = -2; i <= 2; i++) {
      const rule = new THREE.Mesh(new THREE.BoxGeometry(1.32, 0.018, 0.056), mats.ringMetal);
      rule.position.set(0.04, i * 0.3, 0);
      sheetGroup.add(rule);
    }
    sheetGroup.position.set(-0.22, -0.04, -0.1);
    sheetGroup.rotation.set(-0.22, 0.2, 0.08);
    group.add(sheetGroup);

    // Pena 3D melayang menulis di atas kertas
    const penGroup = new THREE.Group();
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.09, 1.35, segs), mats.coverSecondary);
    penGroup.add(barrel);

    const capBand = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.14, segs), mats.goldCoin);
    capBand.position.y = 0.28;
    penGroup.add(capBand);

    const topEraser = new THREE.Mesh(new THREE.SphereGeometry(0.1, segs, segs), mats.coverPrimary);
    topEraser.position.y = 0.7;
    penGroup.add(topEraser);

    const nib = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.32, segs), mats.goldCoin);
    nib.position.y = -0.83;
    nib.rotation.x = Math.PI;
    penGroup.add(nib);

    penGroup.position.set(0.38, 0.16, 0.42);
    penGroup.rotation.set(0.35, -0.2, -0.58);
    group.add(penGroup);

    return function animateNotesHeader(t, pointer) {
      sheetGroup.position.y = -0.04 + Math.sin(t * 1.8) * 0.08;
      sheetGroup.rotation.y = 0.2 + pointer.x * 0.35;
      sheetGroup.rotation.x = -0.22 + pointer.y * 0.25;

      penGroup.position.x = 0.32 + Math.sin(t * 2.4) * 0.18;
      penGroup.position.y = 0.15 + Math.cos(t * 4.8) * 0.07;
      penGroup.rotation.z = -0.58 + Math.sin(t * 2.4) * 0.1;
    };
  }

  function buildFinanceHeaderScene(THREE, group, segs, mats) {
    // Celengan (Piggy Bank) 3D
    const piggy = new THREE.Group();

    const body = new THREE.Mesh(new THREE.SphereGeometry(0.76, segs, segs), mats.piggyBody);
    body.scale.set(1.18, 0.96, 0.95);
    piggy.add(body);

    const snout = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.26, 0.22, segs), mats.piggyAccent);
    snout.rotation.z = Math.PI / 2;
    snout.position.set(0.88, -0.04, 0);
    piggy.add(snout);

    const earGeo = new THREE.ConeGeometry(0.18, 0.34, segs);
    const earL = new THREE.Mesh(earGeo, mats.coverPrimary);
    earL.position.set(0.34, 0.68, 0.32);
    earL.rotation.set(0.25, 0, -0.25);
    piggy.add(earL);

    const earR = new THREE.Mesh(earGeo, mats.coverPrimary);
    earR.position.set(0.34, 0.68, -0.32);
    earR.rotation.set(-0.25, 0, -0.25);
    piggy.add(earR);

    const slot = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.05, 0.09), mats.redMargin);
    slot.position.set(-0.05, 0.73, 0);
    piggy.add(slot);

    const legPositions = [
      [0.4, -0.68, 0.32],
      [0.4, -0.68, -0.32],
      [-0.4, -0.68, 0.32],
      [-0.4, -0.68, -0.32],
    ];
    legPositions.forEach(function (pos) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.1, 0.28, 12), mats.coverPrimary);
      leg.position.set(pos[0], pos[1], pos[2]);
      piggy.add(leg);
    });

    piggy.position.set(-0.15, -0.22, 0);
    group.add(piggy);

    // Koin Emas 3D Berputar di atas celengan
    const coinGroup = new THREE.Group();
    const coinDisc = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.09, segs), mats.goldCoin);
    coinDisc.rotation.x = Math.PI / 2;
    coinGroup.add(coinDisc);

    const coinRim = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.035, 10, segs), mats.goldEdge);
    coinGroup.add(coinRim);

    coinGroup.position.set(-0.18, 0.86, 0.15);
    group.add(coinGroup);

    return function animateFinanceHeader(t, pointer) {
      piggy.rotation.y = -0.35 + Math.sin(t * 1.1) * 0.28 + pointer.x * 0.4;
      piggy.position.y = -0.24 + Math.sin(t * 1.9) * 0.05;

      coinGroup.rotation.y = t * 2.6;
      coinGroup.position.y = 0.82 + Math.sin(t * 2.4) * 0.14;
    };
  }

  async function mountScene(container) {
    if (container.dataset.mounted3d === "1") return;
    container.dataset.mounted3d = "1";

    const sceneType = container.dataset.scene3d;
    const moduleUrl = container.dataset.lazy3d;
    if (!sceneType || !moduleUrl) return;

    let THREE;
    try {
      THREE = await loadThreeModule(moduleUrl);
    } catch (_err) {
      // Gagal memuat modul -> SVG pengganti tetap tampil
      return;
    }

    const isMobile = window.innerWidth < 768;
    const segs = isMobile ? 16 : 28;
    const maxDpr = isMobile ? 1.25 : 1.75;

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: !isMobile, powerPreference: "low-power" });
    } catch (_err) {
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, maxDpr));
    const width = Math.max(120, container.clientWidth);
    const height = Math.max(90, container.clientHeight);
    renderer.setSize(width, height);

    const canvas = renderer.domElement;
    canvas.style.position = "absolute";
    canvas.style.inset = "0";
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    canvas.style.pointerEvents = "none";

    const fallback = container.querySelector(".scene-3d-fallback");
    if (fallback) {
      fallback.style.display = "none";
    }
    container.appendChild(canvas);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, width / height, 0.1, 50);
    camera.position.set(0, 0.1, sceneType === "notebook" ? 4.4 : 4.0);

    const isDarkInit = document.documentElement.classList.contains("dark");
    let pal = getPalette(isDarkInit);

    const ambientLight = new THREE.AmbientLight(0xffffff, pal.ambientIntensity);
    scene.add(ambientLight);

    const keyLight = new THREE.DirectionalLight(pal.keyLightColor, 1.35);
    keyLight.position.set(3, 4, 5);
    scene.add(keyLight);

    const fillLight = new THREE.PointLight(pal.fillLightColor, 0.9, 15);
    fillLight.position.set(-3, -2, 3);
    scene.add(fillLight);

    const mats = {
      coverPrimary: new THREE.MeshStandardMaterial({ color: pal.coverPrimary, roughness: 0.42, metalness: 0.08 }),
      coverSecondary: new THREE.MeshStandardMaterial({ color: pal.coverSecondary, roughness: 0.45, metalness: 0.1 }),
      paper: new THREE.MeshStandardMaterial({ color: pal.paper, roughness: 0.85, metalness: 0.02 }),
      pageFlip: new THREE.MeshStandardMaterial({ color: pal.pageFlip, roughness: 0.8, metalness: 0.02 }),
      redMargin: new THREE.MeshStandardMaterial({ color: pal.redMargin, roughness: 0.5 }),
      ringMetal: new THREE.MeshStandardMaterial({ color: pal.ringMetal, roughness: 0.25, metalness: 0.65 }),
      goldCoin: new THREE.MeshStandardMaterial({ color: pal.goldCoin, roughness: 0.22, metalness: 0.78 }),
      goldEdge: new THREE.MeshStandardMaterial({ color: pal.goldEdge, roughness: 0.28, metalness: 0.82 }),
      piggyBody: new THREE.MeshStandardMaterial({ color: pal.piggyBody, roughness: 0.35, metalness: 0.06 }),
      piggyAccent: new THREE.MeshStandardMaterial({ color: pal.piggyAccent, roughness: 0.5, metalness: 0.04 }),
    };

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    let stepFn;
    if (sceneType === "notebook") {
      stepFn = buildNotebookScene(THREE, rootGroup, segs, mats);
    } else if (sceneType === "notes_header") {
      stepFn = buildNotesHeaderScene(THREE, rootGroup, segs, mats);
    } else {
      stepFn = buildFinanceHeaderScene(THREE, rootGroup, segs, mats);
    }

    // Sinkronisasi warna 3D otomatis saat Mode Terang / Gelap berubah
    window.addEventListener("mynotes:theme-change", function (ev) {
      const nextPal = getPalette(Boolean(ev.detail && ev.detail.dark));
      mats.coverPrimary.color.setHex(nextPal.coverPrimary);
      mats.coverSecondary.color.setHex(nextPal.coverSecondary);
      mats.paper.color.setHex(nextPal.paper);
      mats.pageFlip.color.setHex(nextPal.pageFlip);
      mats.redMargin.color.setHex(nextPal.redMargin);
      mats.ringMetal.color.setHex(nextPal.ringMetal);
      mats.goldCoin.color.setHex(nextPal.goldCoin);
      mats.goldEdge.color.setHex(nextPal.goldEdge);
      mats.piggyBody.color.setHex(nextPal.piggyBody);
      mats.piggyAccent.color.setHex(nextPal.piggyAccent);
      ambientLight.intensity = nextPal.ambientIntensity;
      keyLight.color.setHex(nextPal.keyLightColor);
      fillLight.color.setHex(nextPal.fillLightColor);
    });

    // Interaksi kursor & sentuhan (tanpa menghalangi klik form)
    const pointer = { x: 0, y: 0 };
    function updatePointer(clientX, clientY) {
      pointer.x = (clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
      pointer.y = (clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
    }
    window.addEventListener(
      "pointermove",
      function (e) {
        updatePointer(e.clientX, e.clientY);
      },
      { passive: true }
    );
    window.addEventListener(
      "touchmove",
      function (e) {
        if (e.touches && e.touches[0]) {
          updatePointer(e.touches[0].clientX, e.touches[0].clientY);
        }
      },
      { passive: true }
    );

    let inViewport = true;
    let tabHidden = document.hidden;
    let rafId = null;
    const startTime = performance.now();

    function loop(now) {
      if (tabHidden || !inViewport) {
        rafId = null;
        return;
      }
      const elapsed = (now - startTime) * 0.001;
      stepFn(elapsed, pointer);
      renderer.render(scene, camera);
      rafId = requestAnimationFrame(loop);
    }

    function ensureRunning() {
      if (!rafId && !tabHidden && inViewport) {
        rafId = requestAnimationFrame(loop);
      }
    }

    document.addEventListener("visibilitychange", function () {
      tabHidden = document.hidden;
      ensureRunning();
    });

    if ("IntersectionObserver" in window) {
      const visObs = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            inViewport = entry.isIntersecting;
          });
          ensureRunning();
        },
        { threshold: 0.05 }
      );
      visObs.observe(container);
    }

    if ("ResizeObserver" in window) {
      const resObs = new ResizeObserver(function () {
        const w = Math.max(100, container.clientWidth);
        const h = Math.max(80, container.clientHeight);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h);
      });
      resObs.observe(container);
    }

    ensureRunning();
  }

  function initLazyScenes() {
    const containers = document.querySelectorAll("[data-scene-3d]");
    if (!containers.length) return;

    if ("IntersectionObserver" in window) {
      const lazyObs = new IntersectionObserver(
        function (entries, obs) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              obs.unobserve(entry.target);
              mountScene(entry.target);
            }
          });
        },
        { rootMargin: "120px" }
      );
      containers.forEach(function (el) {
        lazyObs.observe(el);
      });
    } else {
      containers.forEach(function (el) {
        mountScene(el);
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initLazyScenes);
  } else {
    initLazyScenes();
  }
})();
