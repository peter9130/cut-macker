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
