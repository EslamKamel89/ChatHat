const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");

const {
  checkLanguage,
} = require("../../../localization/tests/infrastructure/language.cjs");

const project = "staff-" + randomUUID();
function compose(args, input) {
  return execFileSync(
    "docker",
    [
      "compose",
      "--project-directory",
      ".",
      "-p",
      project,
      "-f",
      __dirname + "/browser.yaml",
      ...args,
    ],
    { input, encoding: "utf8" },
  ).trim();
}

async function journey() {
  const password = randomUUID();
  function bootstrap(action) {
    compose(
      [
        "exec",
        "-T",
        "api",
        "python",
        "-m",
        "chathat.staff.commands.bootstrap",
        action,
        "tester",
      ],
      action === "create" ? password + "\n" : "",
    );
  }
  // Let Docker assign a loopback port before the API reads its public origin.
  compose(["up", "-d", "nginx"]);
  const baseURL = "http://" + compose(["port", "nginx", "80"]);
  process.env.CHATHAT_PUBLIC_ORIGIN = baseURL;
  compose(["up", "-d", "--wait", "--wait-timeout", "90"]);
  bootstrap("create");
  bootstrap("authorize");
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || "chrome",
  });
  try {
    const page = await browser.newPage({ baseURL, locale: "en-US" });
    page.setDefaultTimeout(7000);
    const rejected = await page.request.post("/staff/login", {
      headers: {
        Origin: "http://elsewhere.example",
        Host: "elsewhere.example",
      },
      form: { username: "tester", password },
      maxRedirects: 0,
    });
    assert.equal(rejected.status(), 403);
    const staffHome = page.getByRole("heading", {
      name: "Staff home",
      exact: true,
    });
    async function login() {
      await page.getByLabel("Username").fill("tester");
      await page.getByLabel("Password").fill(password);
      await page.getByRole("button", { name: "Sign in" }).click();
      await staffHome.waitFor();
    }
    await page.goto("/staff/login");
    await page.getByRole("heading", { name: "Staff sign-in" }).waitFor();
    assert.equal(await page.getByRole("navigation").count(), 0);
    await page.getByRole("button", { name: "Switch to light theme" }).click();
    await login();
    await page.locator('html[data-theme="light"]').waitFor();
    const missingCsrf = await page.request.post("/staff/logout", {
      form: {},
      maxRedirects: 0,
    });
    assert.equal(missingCsrf.status(), 403);
    assert.match(missingCsrf.headers()["content-type"], /^text\/html/);
    const navigation = page.getByRole("navigation", {
      name: "Staff workspace",
    });
    const home = navigation.getByRole("link", { name: "Home" });
    assert.equal(await home.getAttribute("aria-current"), "page");
    await home.click();
    await staffHome.waitFor();
    assert.equal(new URL(page.url()).pathname, "/staff");
    await page.setViewportSize({ width: 360, height: 800 });
    await page.getByRole("button", { name: "العربية" }).click();
    await page.locator('html[lang="ar"][dir="rtl"]').waitFor();
    await page.getByRole("heading", { name: "صفحة الموظفين" }).waitFor();
    await page
      .getByRole("navigation", { name: "مساحة عمل الموظفين" })
      .waitFor();
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.getByRole("button", { name: "English" }).click();
    await staffHome.waitFor();
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.waitForURL("**/staff/login");
    assert.equal(await page.getByRole("navigation").count(), 0);
    await login();
    await page.reload();
    await staffHome.waitFor();
    bootstrap("disable");
    assert.equal((await page.request.get("/staff")).status(), 403);
    await page.reload();
    await page.waitForURL("**/staff/login");
    await page.getByRole("heading", { name: "Staff sign-in" }).waitFor();
    assert.equal(await staffHome.count(), 0);
    const owner = await browser.newPage({ baseURL, locale: "ar-EG" });
    const registration = await owner.request.post("/auth/register", {
      headers: { "X-ChatHat-Request": "1" },
      data: {
        organization_name: "Fixture",
        email: "owner@example.com",
        password: randomUUID(),
      },
    });
    assert.equal(registration.status(), 201);
    assert.equal((await owner.request.get("/staff")).status(), 403);
    await owner.goto("/staff");
    await owner.waitForURL("**/staff/login");
    await checkLanguage(owner);
    console.log(
      "Staff layouts, navigation, theme, mobile RTL, CSRF rejection, logout, reload, disable and owner denial passed through Nginx.",
    );
  } finally {
    await browser.close();
  }
}

journey().finally(() => compose(["down"]));
