const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");

async function checkLanguage(owner) {
  const errors = [];
  owner.on("pageerror", (error) => errors.push(error.name));
  owner.setDefaultTimeout(7000);
  const switcher = owner.locator("[data-language-toggle]");
  async function checkPage(lang) {
    const direction = lang === "ar" ? "rtl" : "ltr";
    await owner.locator(`html[lang="${lang}"][dir="${direction}"]`).waitFor();
    assert.equal(await switcher.count(), 1);
    assert.ok(
      await owner.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      new URL(owner.url()).pathname,
    );
  }

  // The owner's browser prefers Arabic. ChatHat still starts in English.
  await checkPage("en");
  await owner.goto("/");
  await checkPage("en");
  await owner.getByRole("button", { name: "العربية" }).click();
  await checkPage("ar");
  await owner.getByText("مساحات عمل الفرق متاحة الآن").waitFor();
  await owner.reload();
  await checkPage("ar");
  await owner.setViewportSize({ width: 360, height: 800 });
  assert.equal((await owner.goto("/missing")).status(), 404);
  await checkPage("ar");
  await owner.getByRole("heading", { name: "الصفحة غير موجودة" }).waitFor();
  await switcher.click();
  await checkPage("en");
  await owner.getByRole("heading", { name: "Page not found" }).waitFor();
  await switcher.click();
  await checkPage("ar");
  await owner.getByRole("link", { name: "العودة إلى الصفحة الرئيسية" }).click();
  await owner.waitForURL("/");

  async function cancelSwitch() {
    const prompt = owner.waitForEvent("dialog");
    const click = switcher.click();
    const dialog = await prompt;
    const warning = dialog.message();
    await dialog.dismiss();
    await click;
    assert.match(warning, /تغيير اللغة/);
    await checkPage("ar");
  }

  for (const path of [
    "/",
    "/register",
    "/sign-in",
    "/dashboard/account",
    "/dashboard/organization",
    "/staff/login",
  ]) {
    await owner.goto(path);
    await checkPage("ar");
  }

  await owner.goto("/dashboard/roles");
  await checkPage("ar");
  const permission = owner.getByRole("checkbox").first();
  await permission.check();
  await cancelSwitch();
  assert.ok(await permission.isChecked());

  await owner.goto("/dashboard/view");
  await checkPage("ar");
  await owner.getByRole("button", { name: "عرض الأعضاء" }).click();
  await owner
    .getByRole("list", { name: "أعضاء المؤسسة" })
    .getByText("owner@example.com")
    .waitFor();
  await owner.getByRole("button", { name: "إرسال دعوة" }).click();
  const access = owner.getByRole("combobox");
  await access.selectOption("true");
  await cancelSwitch();
  assert.equal(await access.inputValue(), "true");
  await access.selectOption("false");
  const email = owner.getByLabel("البريد الإلكتروني");
  await email.fill("invitee@example.com");
  await cancelSwitch();
  assert.equal(await email.inputValue(), "invitee@example.com");
  await owner.getByRole("button", { name: "إنشاء رابط الدعوة" }).click();
  const link = owner.locator("[data-invitation-link]");
  await link.waitFor();
  await owner.getByRole("button", { name: "نسخ الرابط" }).waitFor();
  await email.clear();
  await cancelSwitch();
  const invitation = await link.inputValue();
  assert.ok(
    invitation.startsWith(new URL(owner.url()).origin + "/invitations/accept#"),
  );
  owner.once("dialog", (dialog) => dialog.accept());
  await switcher.click();
  await checkPage("en");
  await owner.getByRole("heading", { name: "Team dashboard" }).waitFor();

  // The page is still open when the customer's session disappears.
  await owner.context().clearCookies({ name: "chathat_session" });
  await owner.getByRole("button", { name: "Load members" }).click();
  await owner.waitForURL("**/sign-in");
  await owner.getByLabel("Email address").waitFor();

  await owner.goto(invitation);
  await owner.getByRole("button", { name: "Accept invitation" }).waitFor();
  await owner.waitForFunction(() => !location.hash);
  await switcher.click();
  await checkPage("ar");
  await owner.waitForFunction(() => !location.hash);
  assert.ok(
    await owner.getByRole("button", { name: "قبول الدعوة" }).isEnabled(),
  );

  await owner.locator("input[type=password]").fill(randomUUID());
  await owner.getByRole("button", { name: "قبول الدعوة" }).click();
  await owner.waitForURL("**/sign-in");
  await checkPage("ar");
  await owner.getByRole("button", { name: "تسجيل الدخول" }).click();
  assert.equal(
    await owner
      .locator("input[type=email]")
      .evaluate((input) => input.validationMessage),
    "يرجى ملء هذا الحقل.",
  );
  await owner.locator("input[type=email]").fill("unknown@example.com");
  await owner.locator("input[type=password]").fill(randomUUID());
  await owner.getByRole("button", { name: "تسجيل الدخول" }).click();
  await owner.getByText("البريد الإلكتروني أو كلمة المرور غير صحيحة").waitFor();
  assert.equal(
    await owner.locator("input[type=email]").inputValue(),
    "unknown@example.com",
  );
  assert.equal(new URL(owner.url()).pathname, "/sign-in");

  assert.equal((await owner.request.get("/staff")).status(), 403);
  await owner.goto("/staff");
  await owner.waitForURL("**/staff/login");
  await checkPage("ar");
  await owner.getByLabel("اسم المستخدم").fill("unknown");
  await owner.getByLabel("كلمة المرور").fill(randomUUID());
  let posts = 0;
  owner.on("request", (request) => {
    if (request.method() === "POST") posts++;
  });
  await owner.getByRole("button", { name: "تسجيل الدخول" }).click();
  await owner.getByText(/تعذر تسجيل الدخول/).waitFor();
  await switcher.click();
  await checkPage("en");
  assert.equal(posts, 1);
  assert.equal(new URL(owner.url()).pathname, "/staff/login");
  await owner.getByRole("heading", { name: "Staff sign-in" }).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "English default, Arabic pages, mobile RTL, localized 404 recovery, HTMX session redirect, inline validation, reload warnings and invitation continuity passed.",
  );
}

module.exports = { checkLanguage };
