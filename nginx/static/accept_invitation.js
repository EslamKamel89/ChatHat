const form = document.querySelector("[data-invitation-acceptance]");
const token = window.location.hash.slice(1);

if (token) {
  history.replaceState(null, "", window.location.pathname);
  form.addEventListener("formdata", (event) => {
    event.formData.set("token", token);
  });
} else {
  const error = form.querySelector("[data-form-error]");
  error.textContent = "Open the original invitation link before continuing.";
  error.hidden = false;
  form.querySelector("button[type=submit]").disabled = true;
}
