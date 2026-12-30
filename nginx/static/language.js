(() => {
  const button = document.querySelector("[data-language-toggle]");
  const validation = JSON.parse(document.body.dataset.validation);

  // Native validation otherwise follows the browser's language.
  document.addEventListener(
    "invalid",
    (event) => {
      const field = event.target;
      const validity = field.validity;
      let message = validation.invalid;
      if (validity.valueMissing) message = validation.required;
      else if (validity.typeMismatch) message = validation.email;
      else if (validity.tooShort) message = validation.short;
      field.setCustomValidity(message);
    },
    true,
  );
  document.addEventListener("input", (event) => {
    event.target.setCustomValidity?.("");
  });

  function fieldChanged(field) {
    if (field.disabled || field.type === "hidden") return false;
    if (field.type === "checkbox")
      return field.checked !== field.defaultChecked;
    if (field.tagName === "SELECT") {
      const initial =
        field.querySelector("option[selected]") || field.options[0];
      return field.value !== initial?.value;
    }
    return field.value !== field.defaultValue;
  }

  function hasUnsavedChanges() {
    if (document.querySelector("[data-invitation-link]")) return true;
    const fields = document.querySelectorAll("input, select");
    return Array.from(fields).some(fieldChanged);
  }

  button.addEventListener("click", () => {
    if (hasUnsavedChanges() && !window.confirm(button.dataset.warning)) return;

    const preference = "chathat_language=" + button.lang;
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie =
      preference + "; Path=/; SameSite=Lax; Max-Age=31536000" + secure;
    if (!document.cookie.split("; ").includes(preference)) {
      window.alert(button.dataset.cookieError);
      return;
    }

    // Never replay a rejected form POST when switching language.
    if (button.dataset.reloadUrl) {
      location.replace(button.dataset.reloadUrl);
      return;
    }

    // The acceptance page clears the fragment on load. Restore it only
    // across this reload so the recipient can still accept the invitation.
    const token = document.querySelector("[data-invitation-token]")?.value;
    if (token) history.replaceState(null, "", "#" + encodeURIComponent(token));
    location.reload();
  });
})();
