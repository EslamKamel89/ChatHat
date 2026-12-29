document.addEventListener("alpine:init", () => {
  Alpine.data("disclosure", () => ({
    open: false,
    toggle() {
      this.open = !this.open;
    },
  }));
});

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
