document.addEventListener("alpine:init", () => {
  Alpine.data("disclosure", () => ({
    open: false,
    toggle() {
      this.open = !this.open;
    },
  }));
});

const acceptanceForm = document.querySelector("[data-invitation-acceptance]");
const invitationToken = acceptanceForm ? window.location.hash.slice(1) : "";
if (acceptanceForm && invitationToken) {
  history.replaceState(null, "", window.location.pathname);
}

for (const form of document.querySelectorAll("form[data-json-endpoint]")) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const error = form.querySelector("[data-form-error]");
    const button = form.querySelector("button[type=submit]");
    const payload = Object.fromEntries(new FormData(form));
    const headers = {
      "Content-Type": "application/json",
      "X-ChatHat-Request": "1",
    };
    if (form.dataset.csrf) headers["X-CSRF-Token"] = form.dataset.csrf;
    if (form === acceptanceForm) {
      if (!invitationToken) {
        error.textContent = "Open the original invitation link before continuing.";
        error.hidden = false;
        return;
      }
      payload.token = invitationToken;
    }
    button.disabled = true;
    error.hidden = true;
    try {
      const response = await fetch(form.dataset.jsonEndpoint, {
        method: "POST",
        headers,
        body: JSON.stringify(payload),
      });
      if (response.ok) {
        window.location.assign(form.dataset.successUrl);
        return;
      }
      const body = await response.json();
      error.textContent = typeof body.detail === "string" ? body.detail : "Check your input.";
    } catch {
      error.textContent = "The request could not be completed. Try again.";
    } finally {
      button.disabled = false;
    }
    error.hidden = false;
  });
}

document.addEventListener("htmx:afterSwap", ({ detail }) => {
  const link = detail.target.querySelector("[data-invitation-link]");
  if (link) link.value = new URL(link.value, window.location.origin).href;
});

document.addEventListener("click", async (event) => {
  const copy = event.target.closest("[data-copy-invitation]");
  if (!copy) return;
  const input = copy.closest("[data-invitation-result]").querySelector("[data-invitation-link]");
  try {
    await navigator.clipboard.writeText(input.value);
    copy.textContent = "Copied";
  } catch {
    input.select();
  }
});

document.addEventListener("htmx:beforeRequest", () => {
  const error = document.querySelector("#dashboard-error");
  if (error) error.hidden = true;
});

document.addEventListener("htmx:responseError", ({ detail }) => {
  const error = document.querySelector("#dashboard-error");
  if (!error) return;
  error.textContent = detail.xhr.status === 422
    ? "Check the invitation email address."
    : "The request could not be completed. Check that you are signed in and have access.";
  error.hidden = false;
});
