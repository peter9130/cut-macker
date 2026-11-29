(() => {
  "use strict";

  const body = document.body;
  const header = document.getElementById("site-header");
  const menuToggle = document.getElementById("menu-toggle");
  const nav = document.getElementById("site-nav");
  const navLinks = nav ? Array.from(nav.querySelectorAll('a[href^="#"]')) : [];

  /* ---------- Header state ---------- */

  const syncHeader = () => {
    header.classList.toggle("is-scrolled", window.scrollY > 12);
  };
  syncHeader();
  window.addEventListener("scroll", syncHeader, { passive: true });

  /* ---------- Mobile navigation ---------- */

  const setNav = (open) => {
    body.classList.toggle("nav-open", open);
    menuToggle.setAttribute("aria-expanded", String(open));
    menuToggle.setAttribute("aria-label", open ? "关闭菜单" : "打开菜单");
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

  /* ---------- Scroll reveal ---------- */

  const revealItems = Array.from(document.querySelectorAll(".reveal"));
  let revealQueued = false;

  const revealVisible = () => {
    revealQueued = false;
    const limit = window.innerHeight * 0.94;
    revealItems.forEach((item) => {
      if (item.classList.contains("is-visible")) return;
      if (item.getBoundingClientRect().top < limit) item.classList.add("is-visible");
    });
  };

  const queueReveal = () => {
    if (revealQueued) return;
    revealQueued = true;
    window.requestAnimationFrame(revealVisible);
  };

  if (revealItems.length) {
    revealVisible();
    window.addEventListener("scroll", queueReveal, { passive: true });
    window.addEventListener("resize", queueReveal, { passive: true });
    window.addEventListener("load", queueReveal);
    window.setTimeout(revealVisible, 120);
  }

  /* ---------- Scrollspy ---------- */

  const sections = navLinks
    .map((link) => document.querySelector(link.getAttribute("href")))
    .filter(Boolean);

  if ("IntersectionObserver" in window && sections.length) {
    const setActive = (id) => {
      navLinks.forEach((link) => {
        const active = link.getAttribute("href") === `#${id}`;
        if (active) link.setAttribute("aria-current", "true");
        else link.removeAttribute("aria-current");
      });
    };

    const spy = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible) setActive(visible.target.id);
      },
      { rootMargin: "-42% 0px -50% 0px", threshold: 0 }
    );

    sections.forEach((section) => spy.observe(section));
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
    let current = 0;

    const render = (index) => {
      current = (index + galleryButtons.length) % galleryButtons.length;
      const button = galleryButtons[current];
      const thumb = button.querySelector("img");

      lightboxImg.src = button.dataset.full || thumb.src;
      lightboxImg.alt = thumb ? thumb.alt : "";
      lightboxCaption.textContent = button.dataset.caption || "";
      lightboxCount.textContent = `${String(current + 1).padStart(2, "0")} / ${String(
        galleryButtons.length
      ).padStart(2, "0")}`;
    };

    const openLightbox = (index) => {
      render(index);
      body.classList.add("lightbox-open");
      if (typeof lightbox.showModal === "function") lightbox.showModal();
      else lightbox.setAttribute("open", "");
    };

    galleryButtons.forEach((button, index) => {
      button.addEventListener("click", () => openLightbox(index));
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
})();
