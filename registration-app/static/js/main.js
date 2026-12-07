// WIT Student Registration: progressive enhancements for the registration form.
//
// Without JavaScript the form still works: the browser's built-in validation
// runs, every program is listed (grouped by school) and the server validates
// everything. With JavaScript, users also get:
//   - a program list filtered to the selected school
//   - inline error messages and an error summary, matching the server's wording
//   - a live review of their answers
//   - protection against double submission
// The server remains authoritative: anything checked here is checked again there.
"use strict";

document.documentElement.classList.add("js");

const NAME_MAX = 100;
const EMAIL_MAX = 254;
const EMAIL_LOCAL_MAX = 64;
const NAME_ALLOWED = /^[\p{L}\p{M} '’.-]+$/u;
const HAS_LETTER = /\p{L}/u;
const EMAIL_LOCAL = /^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*$/;
const DOMAIN_LABEL = "[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?";
const EMAIL_DOMAIN = new RegExp(`^${DOMAIN_LABEL}(?:\\.${DOMAIN_LABEL})*\\.[A-Za-z]{2,63}$`);
const EMAIL_FORMAT_MESSAGE = "Enter an email address in the format name@example.com.";

const clean = (value) => value.normalize("NFC").trim().split(/\s+/).filter(Boolean).join(" ");

function validateName(raw, label) {
  const value = clean(raw);
  const Label = label.charAt(0).toUpperCase() + label.slice(1);
  if (!value) return `Enter your ${label}.`;
  if (value.length > NAME_MAX) return `${Label} must be ${NAME_MAX} characters or fewer.`;
  if (!NAME_ALLOWED.test(value)) {
    return `${Label} can only contain letters, spaces, hyphens, apostrophes and periods.`;
  }
  if (!HAS_LETTER.test(value)) return `${Label} must contain at least one letter.`;
  return "";
}

function validateEmail(raw) {
  const value = clean(raw);
  if (!value) return "Enter your email address.";
  if (value.length > EMAIL_MAX) return `Email address must be ${EMAIL_MAX} characters or fewer.`;
  const parts = value.split("@");
  if (parts.length !== 2) return EMAIL_FORMAT_MESSAGE;
  const [local, domain] = parts;
  if (local.length > EMAIL_LOCAL_MAX || !EMAIL_LOCAL.test(local) || !EMAIL_DOMAIN.test(domain)) {
    return EMAIL_FORMAT_MESSAGE;
  }
  return "";
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("[data-registration-form]");
  if (!form) return;

  form.noValidate = true; // replace browser bubbles with consistent inline messages

  const field = (name) => document.getElementById(`field-${name}`);
  const school = field("school");
  const program = field("program");
  const programHint = document.querySelector("[data-program-hint]");
  const summary = document.querySelector("[data-error-summary]");
  const summaryTitle = document.querySelector("[data-error-summary-title]");
  const summaryList = document.querySelector("[data-error-summary-list]");
  const submit = form.querySelector("[data-submit]");
  const submitLabel = form.querySelector("[data-submit-label]");

  // ----- Dynamic program list -----
  const programGroups = Array.from(program.querySelectorAll("optgroup")).map((group) =>
    group.cloneNode(true)
  );

  function renderPrograms({ announce } = { announce: false }) {
    const previous = program.value;
    program.querySelectorAll("optgroup").forEach((group) => group.remove());
    const group = programGroups.find((g) => g.dataset.school === school.value);

    if (!group) {
      program.value = "";
      program.disabled = true;
      programHint.textContent = "Select a school first to see its programs. Programs are illustrative only.";
      return;
    }
    program.appendChild(group.cloneNode(true));
    program.disabled = false;
    const stillValid = Array.from(program.options).some((o) => o.value && o.value === previous);
    program.value = stillValid ? previous : "";
    const schoolName = school.options[school.selectedIndex].text;
    programHint.textContent =
      announce && previous && !stillValid
        ? `Your previous program was cleared because it is not offered by the ${schoolName}.`
        : `Programs offered by the ${schoolName}. They are illustrative only.`;
  }

  // ----- Validation -----
  const rules = {
    first_name: () => validateName(field("first_name").value, "first name"),
    last_name: () => validateName(field("last_name").value, "last name"),
    email: () => validateEmail(field("email").value),
    campus: () => (field("campus").value ? "" : "Select a campus."),
    school: () => (school.value ? "" : "Select a school."),
    program: () => (program.value ? "" : "Select a program."),
    confirm: () => (field("confirm").checked ? "" : "Confirm that your information is accurate."),
  };
  const order = Object.keys(rules);
  const touched = new Set();

  function showError(name, message) {
    const input = field(name);
    const wrapper = form.querySelector(`[data-field="${name}"]`);
    const error = document.getElementById(`${name}-error`);
    error.querySelector("[data-error-text]").textContent = message;
    error.hidden = !message;
    wrapper.classList.toggle("field--invalid", Boolean(message));
    if (message) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
  }

  function validateField(name) {
    const message = rules[name]();
    showError(name, message);
    return message;
  }

  function updateSummary(errors) {
    summaryList.replaceChildren(
      ...errors.map(([name, message]) => {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.href = `#field-${name}`;
        link.textContent = message;
        item.appendChild(link);
        return item;
      })
    );
    summaryTitle.textContent =
      errors.length === 1
        ? "There is 1 problem with your registration"
        : `There are ${errors.length} problems with your registration`;
    summary.hidden = errors.length === 0;
  }

  // Error summary links move focus to the field (not just scroll to it).
  summary.addEventListener("click", (event) => {
    const link = event.target.closest("a[href^='#field-']");
    if (!link) return;
    event.preventDefault();
    const target = document.getElementById(link.getAttribute("href").slice(1));
    if (target && !target.disabled) target.focus();
    else school.focus();
  });

  order.forEach((name) => {
    const input = field(name);
    const revalidate = () => {
      if (touched.has(name) || input.getAttribute("aria-invalid") === "true") validateField(name);
    };
    input.addEventListener("blur", () => {
      if (input.value || input.checked) touched.add(name);
      revalidate();
    });
    input.addEventListener("change", () => {
      touched.add(name);
      revalidate();
    });
    input.addEventListener("input", () => {
      if (input.getAttribute("aria-invalid") === "true") validateField(name);
    });
  });

  school.addEventListener("change", () => {
    renderPrograms({ announce: true });
    if (program.getAttribute("aria-invalid") === "true" || touched.has("program")) {
      validateField("program");
    }
    updateReview();
  });

  form.addEventListener("submit", (event) => {
    const errors = order.map((name) => [name, validateField(name)]).filter(([, message]) => message);
    order.forEach((name) => touched.add(name));
    if (errors.length) {
      event.preventDefault();
      updateSummary(errors);
      summary.focus();
      return;
    }
    summary.hidden = true;
    submit.disabled = true; // prevent double submission
    form.setAttribute("aria-busy", "true");
    submitLabel.textContent = "Submitting…";
  });

  // Re-enable the button if the page is restored from the back/forward cache.
  window.addEventListener("pageshow", () => {
    submit.disabled = false;
    form.removeAttribute("aria-busy");
    submitLabel.textContent = "Submit registration";
  });

  // ----- Live review -----
  const review = document.querySelector("[data-review]");
  const reviewFallback = document.querySelector("[data-review-fallback]");
  const reviewName = document.querySelector("[data-review-name]");

  function setReview(element, value, emptyText) {
    element.textContent = value || emptyText;
    element.classList.toggle("is-empty", !value);
  }

  function selectedText(select) {
    return select.value ? select.options[select.selectedIndex].text : "";
  }

  function updateReview() {
    const name = clean(`${field("first_name").value} ${field("last_name").value}`);
    setReview(reviewName, name, "Not entered yet");
    setReview(
      document.querySelector('[data-review-for="email"]'),
      clean(field("email").value),
      "Not entered yet"
    );
    ["campus", "school", "program"].forEach((name) => {
      setReview(
        document.querySelector(`[data-review-for="${name}"]`),
        selectedText(field(name)),
        "Not selected yet"
      );
    });
  }

  review.hidden = false;
  reviewFallback.hidden = true;
  form.addEventListener("input", updateReview);
  form.addEventListener("change", updateReview);

  // ----- Initial state (also restores values re-rendered by the server) -----
  renderPrograms();
  updateReview();
  if (!summary.hidden) summary.focus();
});
