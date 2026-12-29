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
