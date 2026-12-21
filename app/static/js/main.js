/* VYRO Client Interaction Script (CSP-safe, no inline handlers) */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Mobile Navigation Drawer with `inert` background trapping
  const openBtn = document.querySelector("[data-drawer-open]");
  const closeBtn = document.querySelector("[data-drawer-close]");
  const drawer = document.getElementById("mobile-drawer");
  const mainShell = document.getElementById("main-content");
  const footerShell = document.getElementById("site-footer");

  const setDrawerState = (isOpen) => {
    if (!drawer || !openBtn) return;
    if (isOpen) {
      drawer.hidden = false;
      requestAnimationFrame(() => drawer.classList.add("is-open"));
      openBtn.setAttribute("aria-expanded", "true");
      if (mainShell) mainShell.inert = true;
      if (footerShell) footerShell.inert = true;
      closeBtn?.focus();
    } else {
      drawer.classList.remove("is-open");
      openBtn.setAttribute("aria-expanded", "false");
      if (mainShell) mainShell.inert = false;
      if (footerShell) footerShell.inert = false;
      setTimeout(() => {
        if (!drawer.classList.contains("is-open")) {
          drawer.hidden = true;
        }
      }, 240);
      openBtn.focus();
    }
  };

  openBtn?.addEventListener("click", () => setDrawerState(true));
  closeBtn?.addEventListener("click", () => setDrawerState(false));

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && drawer && !drawer.hidden) {
      setDrawerState(false);
    }
  });

  // 2. Dismissible Flash Alerts
  document.querySelectorAll("[data-alert-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const alertBox = btn.closest(".alert");
      if (alertBox) alertBox.remove();
    });
  });

  // 3. Accessible Password Visibility Toggles
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = targetId ? document.getElementById(targetId) : null;
      if (!input) return;
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-pressed", String(!showing));
      btn.textContent = showing ? "Show" : "Hide";
    });
  });

  // 4. Prevent accidental double-submits on POST forms after valid submission
  document.querySelectorAll("form[method='POST'], form[method='post']").forEach((form) => {
    form.addEventListener("submit", () => {
      if (form.checkValidity()) {
        const submitBtn = form.querySelector("button[type='submit'], input[type='submit']");
        if (submitBtn && !submitBtn.dataset.allowRepeat) {
          setTimeout(() => {
            submitBtn.disabled = true;
          }, 10);
        }
      }
    });
  });
});
