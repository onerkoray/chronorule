"use strict";
(() => {
  const media = matchMedia("(prefers-color-scheme: dark)");
  let choice = null;
  try {
    choice = localStorage.getItem("theme");
  } catch {}
  function paint() {
    const mode = ["dark", "light"].includes(choice)
      ? choice
      : media.matches
        ? "dark"
        : "light";
    const root = document.documentElement;
    root.dataset.theme = mode;
    root.classList.toggle("dark", mode === "dark");
    const button = document.getElementById("theme");
    if (button) {
      button.title =
        mode === "dark" ? "Switch to light mode" : "Switch to dark mode";
      button.setAttribute("aria-label", button.title);
    }
  }
  paint();
  media.addEventListener("change", paint);
  addEventListener("storage", (e) => {
    if (e.key === "theme") {
      choice = e.newValue;
      paint();
    }
  });
  document.addEventListener("DOMContentLoaded", () => {
    paint();
    document.getElementById("theme").addEventListener("click", () => {
      choice =
        document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      try {
        localStorage.setItem("theme", choice);
      } catch {}
      paint();
    });
    const more = document.querySelector(".kd-family");
    document.addEventListener("click", (e) => {
      if (!more.contains(e.target)) more.open = false;
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && more.open) {
        more.open = false;
        more.querySelector("summary").focus();
      }
      if (
        e.key !== "/" ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        e.target.matches("input,textarea,select,[contenteditable]") ||
        document.querySelector("dialog[open]")
      )
        return;
      const input = [
        ...document.querySelectorAll(
          "main input:not([type=file]),main select,main textarea",
        ),
      ].find((el) => el.offsetWidth && !el.disabled);
      if (input) {
        e.preventDefault();
        input.focus();
      }
    });
  });
})();
