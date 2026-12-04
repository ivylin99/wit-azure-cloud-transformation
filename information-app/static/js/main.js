// WIT Informational Website: progressive enhancements.
// The page is fully usable without JavaScript: the navigation list is simply
// always visible. With JavaScript, small screens get a toggle menu, and the
// navigation highlights the section currently in view.
"use strict";

// Runs immediately (script is in <head>) so CSS can apply JS-only styles
// before first paint, avoiding a flash of the open mobile menu.
document.documentElement.classList.add("js");

document.addEventListener("DOMContentLoaded", () => {
  const header = document.querySelector("[data-site-header]");
  const toggle = document.querySelector("[data-nav-toggle]");
  const toggleLabel = document.querySelector("[data-nav-toggle-label]");
  const links = Array.from(document.querySelectorAll("[data-nav-link]"));
  const desktop = window.matchMedia("(min-width: 1024px)");

  // ----- Mobile navigation toggle -----
  const isOpen = () => toggle.getAttribute("aria-expanded") === "true";
  const setOpen = (open) => {
    toggle.setAttribute("aria-expanded", String(open));
    header.classList.toggle("is-nav-open", open);
    toggleLabel.textContent = open ? "Close menu" : "Open menu";
  };

  if (header && toggle && toggleLabel) {
    toggle.addEventListener("click", () => setOpen(!isOpen()));

    // Close after choosing a section.
    links.forEach((link) => link.addEventListener("click", () => setOpen(false)));

    // Escape closes the menu and returns focus to the toggle.
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && isOpen()) {
        setOpen(false);
        toggle.focus();
      }
    });

    // Clicking outside the header closes the menu.
    document.addEventListener("click", (event) => {
      if (isOpen() && !header.contains(event.target)) setOpen(false);
    });

    // Reset when the viewport grows to the desktop layout.
    desktop.addEventListener("change", (event) => {
      if (event.matches) setOpen(false);
    });
  }

  // ----- Highlight the section in view -----
  const sections = links
    .map((link) => document.querySelector(link.getAttribute("href")))
    .filter(Boolean);

  if ("IntersectionObserver" in window && sections.length) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          links.forEach((link) => {
            if (link.getAttribute("href") === `#${entry.target.id}`) {
              link.setAttribute("aria-current", "true");
            } else {
              link.removeAttribute("aria-current");
            }
          });
        });
      },
      // A section counts as "current" when it crosses the middle of the viewport.
      { rootMargin: "-45% 0px -50% 0px" }
    );
    sections.forEach((section) => observer.observe(section));
  }
});
