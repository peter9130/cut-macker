(() => {
  "use strict";

  const body = document.body;
  const header = document.getElementById("site-header");
  const menuToggle = document.getElementById("menu-toggle");
  const nav = document.getElementById("site-nav");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(pointer: fine)").matches;

  /* ---------- Header state & mobile navigation ---------- */

  const syncHeader = () => {
    if (header) header.classList.toggle("is-scrolled", window.scrollY > 12);
  };

  const setNav = (open) => {
    body.classList.toggle("nav-open", open);
    if (menuToggle) {
      menuToggle.setAttribute("aria-expanded", String(open));
      menuToggle.setAttribute("aria-label", open ? "关闭菜单" : "打开菜单");
    }
  };

  if (menuToggle && nav) {
    menuToggle.addEventListener("click", () => {
      setNav(!body.classList.contains("nav-open"));
    });

    nav.addEventListener("click", (event) => {
      if (event.target.closest("a")) setNav(false);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && body.classList.contains("nav-open")) {
        setNav(false);
        menuToggle.focus();
      }
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 960 && body.classList.contains("nav-open")) setNav(false);
    });
  }

  /* ---------- Scroll progress & back to top ---------- */

  const progressBar = document.getElementById("scroll-progress");
  const toTop = document.getElementById("to-top");

  const syncScrollUi = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const progress = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
    if (progressBar) progressBar.style.setProperty("--progress", progress.toFixed(4));
    if (toTop) toTop.classList.toggle("is-visible", window.scrollY > 680);
  };

  if (toTop) {
    toTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    });
  }

  /* ---------- Scroll reveal & counters ---------- */

  const revealItems = Array.from(document.querySelectorAll(".reveal"));
  const counters = Array.from(document.querySelectorAll("[data-count]"));
  let revealQueued = false;

  const animateCounter = (el) => {
    if (el.dataset.counted === "true") return;
    el.dataset.counted = "true";

    const target = Number(el.dataset.count);
    const prefix = el.dataset.prefix || "";
    const suffix = el.dataset.suffix || "";
    if (!Number.isFinite(target) || reduceMotion || target === 0) {
      el.textContent = `${prefix}${target}${suffix}`;
      return;
    }

    const duration = 1100;
    const start = performance.now();

    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = `${prefix}${Math.round(target * eased)}${suffix}`;
      if (t < 1) window.requestAnimationFrame(tick);
      else el.textContent = `${prefix}${target}${suffix}`;
    };

    window.requestAnimationFrame(tick);
  };

  const checkVisible = () => {
    revealQueued = false;
    const limit = window.innerHeight * 0.94;

    revealItems.forEach((item) => {
      if (item.classList.contains("is-visible")) return;
      if (item.getBoundingClientRect().top < limit) item.classList.add("is-visible");
    });

    counters.forEach((counter) => {
      if (counter.dataset.counted === "true") return;
      if (counter.getBoundingClientRect().top < window.innerHeight * 0.92) animateCounter(counter);
    });
  };

  const queueCheck = () => {
    if (revealQueued) return;
    revealQueued = true;
    window.requestAnimationFrame(checkVisible);
  };

  /* ---------- Sticky section navigation ---------- */

  const spyGroups = [];
  const collectSpy = (linkSelector) => {
    const links = Array.from(document.querySelectorAll(linkSelector));
    if (!links.length) return;
    const sections = links
      .map((link) => {
        const hash = link.getAttribute("href");
        return hash && hash.startsWith("#") ? document.querySelector(hash) : null;
      })
      .filter(Boolean);
    if (sections.length) spyGroups.push({ links, sections });
  };

  collectSpy(".section-tabs a");
  collectSpy(".guide-toc nav a");

  const updateSpies = () => {
    if (!spyGroups.length) return;
    const line = window.scrollY + 170;
    spyGroups.forEach(({ links, sections }) => {
      let active = sections[0];
      sections.forEach((section) => {
        if (section.getBoundingClientRect().top + window.scrollY <= line) active = section;
      });
      links.forEach((link) => {
        const on = link.getAttribute("href") === `#${active.id}`;
        link.classList.toggle("is-active", on);
        if (on) link.setAttribute("aria-current", "true");
        else link.removeAttribute("aria-current");
      });
    });
  };

  /* ---------- Hero parallax & spotlight ---------- */

  const hero = document.querySelector(".home-hero");
  if (hero && finePointer && !reduceMotion) {
    let frame = 0;
    let targetX = 0;
    let targetY = 0;

    const applyParallax = () => {
      frame = 0;
      hero.style.setProperty("--px", targetX.toFixed(3));
      hero.style.setProperty("--py", targetY.toFixed(3));
    };

    hero.addEventListener(
      "pointermove",
      (event) => {
        const rect = hero.getBoundingClientRect();
        const x = (event.clientX - rect.left) / rect.width;
        const y = (event.clientY - rect.top) / rect.height;
        targetX = (x - 0.5) * 2;
        targetY = (y - 0.5) * 2;
        hero.style.setProperty("--spot-x", `${(x * 100).toFixed(1)}%`);
        hero.style.setProperty("--spot-y", `${(y * 100).toFixed(1)}%`);
        if (!frame) frame = window.requestAnimationFrame(applyParallax);
      },
      { passive: true }
    );

    hero.addEventListener("pointerleave", () => {
      targetX = 0;
      targetY = 0;
      if (!frame) frame = window.requestAnimationFrame(applyParallax);
    });
  }

  /* ---------- Before / after comparison ---------- */

  const compare = document.getElementById("compare");
  const compareRange = document.getElementById("compare-range");

  if (compare && compareRange) {
    const updateCompare = () => {
      compare.style.setProperty("--pos", `${compareRange.value}%`);
    };
    updateCompare();
    compareRange.addEventListener("input", updateCompare);
    compareRange.addEventListener("change", updateCompare);
  }

  /* ---------- Install tabs ---------- */

  const tabs = Array.from(document.querySelectorAll(".tab"));
  const panels = Array.from(document.querySelectorAll(".tab-panel"));

  const activateTab = (tab) => {
    tabs.forEach((item) => {
      const active = item === tab;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-selected", String(active));
      item.tabIndex = active ? 0 : -1;
    });

    panels.forEach((panel) => {
      panel.hidden = panel.id !== tab.getAttribute("aria-controls");
    });
  };

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activateTab(tab));
    tab.addEventListener("keydown", (event) => {
      let nextIndex = null;
      if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
      if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") nextIndex = 0;
      if (event.key === "End") nextIndex = tabs.length - 1;
      if (nextIndex === null) return;
      event.preventDefault();
      tabs[nextIndex].focus();
      activateTab(tabs[nextIndex]);
    });
  });

  /* ---------- Copy buttons ---------- */

  const copyText = async (text) => {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (error) {
        /* fall through to the legacy path */
      }
    }
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.top = "-9999px";
    document.body.appendChild(helper);
    helper.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (error) {
      ok = false;
    }
    helper.remove();
    return ok;
  };

  document.querySelectorAll("[data-copy-target]").forEach((button) => {
    const label = button.querySelector("span");
    const defaultLabel = label ? label.textContent : "复制";

    button.addEventListener("click", async () => {
      const target = document.getElementById(button.dataset.copyTarget);
      if (!target) return;

      const ok = await copyText(target.textContent.replace(/\n$/, ""));
      if (label) label.textContent = ok ? "已复制" : "复制失败";
      button.classList.toggle("is-copied", ok);

      window.setTimeout(() => {
        if (label) label.textContent = defaultLabel;
        button.classList.remove("is-copied");
      }, 1800);
    });
  });

  /* ---------- Gallery lightbox ---------- */

  const lightbox = document.getElementById("lightbox");
  const lightboxImg = document.getElementById("lightbox-img");
  const lightboxCaption = document.getElementById("lightbox-caption");
  const lightboxCount = document.getElementById("lightbox-count");
  const lightboxPrev = document.getElementById("lightbox-prev");
  const lightboxNext = document.getElementById("lightbox-next");
  const lightboxClose = document.getElementById("lightbox-close");
  const galleryButtons = Array.from(document.querySelectorAll(".gallery-btn"));

  if (lightbox && lightboxImg && galleryButtons.length) {
    let visibleButtons = galleryButtons.slice();
    let current = 0;

    const render = (index) => {
      if (!visibleButtons.length) return;
      current = (index + visibleButtons.length) % visibleButtons.length;
      const button = visibleButtons[current];
      const thumb = button.querySelector("img");

      lightboxImg.src = button.dataset.full || thumb.src;
      lightboxImg.alt = thumb ? thumb.alt : "";
      lightboxCaption.textContent = button.dataset.caption || "";
      lightboxCount.textContent = `${String(current + 1).padStart(2, "0")} / ${String(
        visibleButtons.length
      ).padStart(2, "0")}`;
    };

    const openLightbox = (button) => {
      visibleButtons = galleryButtons.filter((item) => {
        const figure = item.closest(".gallery-item");
        return !figure || !figure.hidden;
      });
      render(visibleButtons.indexOf(button));
      body.classList.add("lightbox-open");
      if (typeof lightbox.showModal === "function") lightbox.showModal();
      else lightbox.setAttribute("open", "");
    };

    galleryButtons.forEach((button) => {
      button.addEventListener("click", () => openLightbox(button));
    });

    lightboxPrev.addEventListener("click", () => render(current - 1));
    lightboxNext.addEventListener("click", () => render(current + 1));
    lightboxClose.addEventListener("click", () => lightbox.close());

    lightbox.addEventListener("click", (event) => {
      if (event.target === lightbox) lightbox.close();
    });

    lightbox.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        render(current - 1);
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        render(current + 1);
      }
    });

    lightbox.addEventListener("close", () => {
      body.classList.remove("lightbox-open");
      lightboxImg.src = "";
    });
  }

  /* ---------- Gallery filters ---------- */

  const chips = Array.from(document.querySelectorAll(".filter-chip"));
  const galleryItems = Array.from(document.querySelectorAll(".gallery-full .gallery-item"));
  const galleryCount = document.getElementById("gallery-count");
  const galleryEmpty = document.getElementById("gallery-empty");

  if (chips.length && galleryItems.length) {
    const applyFilter = (key) => {
      let shown = 0;

      galleryItems.forEach((item) => {
        const show = key === "all" || item.dataset.category === key;
        item.hidden = !show;
        item.classList.remove("filter-in");
        if (show) {
          item.classList.add("is-visible");
          void item.offsetWidth;
          item.classList.add("filter-in");
          shown += 1;
        }
      });

      chips.forEach((chip) => {
        const active = chip.dataset.filter === key;
        chip.classList.toggle("is-active", active);
        chip.setAttribute("aria-pressed", String(active));
      });

      if (galleryCount) galleryCount.textContent = `${shown} 张截图`;
      if (galleryEmpty) galleryEmpty.hidden = shown !== 0;
      if (lightbox && lightbox.open) lightbox.close();
    };

    chips.forEach((chip) => {
      chip.addEventListener("click", () => applyFilter(chip.dataset.filter));
    });
  }

  /* ---------- Latest GitHub release ---------- */

  const latestHook = document.querySelector(
    "[data-latest], [data-latest-version], [data-latest-release-page], [data-latest-status]"
  );

  if (latestHook) {
    const API = "https://api.github.com/repos/peter9130/cut-macker/releases/latest";
    const CACHE_KEY = "cm-latest-release-v1";
    const CACHE_TTL = 10 * 60 * 1000;
    const RELEASE_PAGE = "https://github.com/peter9130/cut-macker/releases/latest";
    const statusEl = document.querySelector("[data-latest-status]");

    const setStatus = (text, state) => {
      if (!statusEl) return;
      statusEl.textContent = text;
      statusEl.classList.remove("is-ready", "is-failed");
      if (state) statusEl.classList.add(state);
    };

    const isSafeDownload = (url) =>
      typeof url === "string" &&
      /^https:\/\/github\.com\/peter9130\/cut-macker\/releases\/download\//.test(url);

    const readCache = () => {
      try {
        const raw = window.sessionStorage.getItem(CACHE_KEY);
        if (!raw) return null;
        const cached = JSON.parse(raw);
        if (!cached || !cached.data || !cached.at) return null;
        return cached;
      } catch (error) {
        return null;
      }
    };

    const writeCache = (data) => {
      try {
        window.sessionStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), data }));
      } catch (error) {
        /* private mode / storage disabled */
      }
    };

    const fetchLatest = async () => {
      const response = await fetch(API, {
        headers: { Accept: "application/vnd.github+json" },
        cache: "no-store"
      });
      if (!response.ok) throw new Error(`GitHub API ${response.status}`);
      return response.json();
    };

    const detectAutoTarget = async () => {
      if (/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent)) return null;
      if (/Mac/i.test(navigator.userAgent) && navigator.maxTouchPoints > 1) return null;
      if (window.matchMedia("(pointer: coarse)").matches || window.innerWidth < 820) return null;

      const platform =
        (navigator.userAgentData && navigator.userAgentData.platform) ||
        navigator.platform ||
        "";

      if (/Mac/i.test(platform)) {
        let arch = "";
        if (navigator.userAgentData && navigator.userAgentData.getHighEntropyValues) {
          try {
            const values = await navigator.userAgentData.getHighEntropyValues(["architecture"]);
            arch = values.architecture || "";
          } catch (error) {
            arch = "";
          }
        }
        if (/x86/i.test(arch)) return { key: "mac-x64", label: "下载 Intel Mac 版" };
        if (/arm/i.test(arch)) return { key: "mac-arm64", label: "下载 macOS 版" };
        return null;
      }

      if (/Win/i.test(platform)) return { key: "win-x64", label: "下载 Windows 版" };
      if (/Linux/i.test(platform)) return { key: "linux-x64", label: "下载 Linux 版" };
      return null;
    };

    const formatSize = (bytes) => `${(Number(bytes) / 1048576).toFixed(1)} MB`;

    const applyRelease = async (release) => {
      const tag = typeof release.tag_name === "string" ? release.tag_name.trim() : "";
      if (!tag) throw new Error("missing tag_name");

      const version = tag.replace(/^v/i, "");
      const versionTag = `v${version}`;
      const assets = Array.isArray(release.assets) ? release.assets : [];

      const findAsset = (pattern) =>
        assets.find(
          (asset) =>
            asset &&
            pattern.test(asset.name || "") &&
            isSafeDownload(asset.browser_download_url)
        ) || null;

      const assetMap = {
        "mac-arm64": findAsset(/macos-arm64\.dmg$/i) || findAsset(/macos-arm64\.zip$/i),
        "mac-x64": findAsset(/macos-x86_64\.dmg$/i) || findAsset(/macos-x86_64\.zip$/i),
        "win-x64": findAsset(/windows-x64-setup\.exe$/i) || findAsset(/windows-x64\.zip$/i),
        "linux-x64": findAsset(/linux-x86_64\.tar\.gz$/i),
        sums: findAsset(/sha256sums\.txt$/i),
        packaging: findAsset(/readme-packaging\.txt$/i)
      };

      document.querySelectorAll("[data-latest-version]").forEach((element) => {
        element.textContent = versionTag;
      });
      document.querySelectorAll("[data-latest-version-plain]").forEach((element) => {
        element.textContent = version;
      });

      document.querySelectorAll("[data-latest-size]").forEach((element) => {
        const asset = assetMap[element.dataset.latestSize];
        if (asset && Number(asset.size) > 0) element.textContent = formatSize(asset.size);
      });

      document.querySelectorAll("[data-latest]").forEach((link) => {
        const key = link.dataset.latest;
        if (key === "auto") return;
        const asset = assetMap[key];
        if (asset) link.href = asset.browser_download_url;
      });

      const auto = await detectAutoTarget();
      document.querySelectorAll('[data-latest="auto"]').forEach((link) => {
        const label = link.querySelector("[data-latest-auto-label]");
        if (!auto || !assetMap[auto.key]) {
          link.href = body.classList.contains("page-download") ? "#downloads" : "download.html";
          if (label) label.textContent = "选择下载";
          return;
        }
        link.href = assetMap[auto.key].browser_download_url;
        if (label) label.textContent = auto.label;
        link.setAttribute("title", `${auto.label} · ${versionTag}`);
      });

      const releaseUrl =
        typeof release.html_url === "string" &&
        /^https:\/\/github\.com\/peter9130\/cut-macker\/releases\//.test(release.html_url)
          ? release.html_url
          : RELEASE_PAGE;

      document.querySelectorAll("[data-latest-release-page]").forEach((link) => {
        link.href = releaseUrl;
      });

      setStatus(`最新版本 ${versionTag} · 已同步 GitHub Releases`, "is-ready");
    };

    (async () => {
      const cached = readCache();

      if (cached && Date.now() - cached.at < CACHE_TTL) {
        try {
          await applyRelease(cached.data);
          return;
        } catch (error) {
          /* try the network instead */
        }
      }

      try {
        const release = await fetchLatest();
        await applyRelease(release);
        writeCache(release);
      } catch (error) {
        if (cached) {
          try {
            await applyRelease(cached.data);
            setStatus("已使用缓存的最新版本信息", "is-ready");
            return;
          } catch (cachedError) {
            /* fall through */
          }
        }
        setStatus("暂时无法获取最新版本，正在显示已知版本 v0.13.2", "is-failed");
      }
    })();
  }

  /* ---------- One scroll pipeline ---------- */

  let ticking = false;

  const onScroll = () => {
    if (ticking) return;
    ticking = true;
    window.requestAnimationFrame(() => {
      ticking = false;
      syncHeader();
      syncScrollUi();
      checkVisible();
      updateSpies();
    });
  };

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", () => {
    onScroll();
  });
  window.addEventListener("load", () => {
    syncHeader();
    syncScrollUi();
    checkVisible();
    updateSpies();
  });

  syncHeader();
  syncScrollUi();
  checkVisible();
  updateSpies();
  window.setTimeout(() => {
    checkVisible();
    updateSpies();
  }, 160);
})();
