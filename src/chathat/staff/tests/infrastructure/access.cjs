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
  function bootstrap(action, ...permissions) {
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
        ...permissions,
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
  bootstrap("grant", "staff.access");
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
    const organizations = navigation.getByRole("link", {
      name: "Organizations",
    });
    assert.equal(await organizations.count(), 0);
    assert.equal(
      (await page.request.get("/staff/organizations")).status(),
      403,
    );
    bootstrap("grant", "--all");
    await page.reload();
    await organizations.click();
    await page.getByText("No organizations yet.").waitFor();
    compose(
      [
        "exec",
        "-T",
        "test-db",
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "browser",
        "-d",
        "staff_browser",
      ],
      "INSERT INTO organizations (name) SELECT 'Workspace ' || n FROM generate_series(1,21) AS n;",
    );
    await page.reload();
    assert.equal(await page.locator("tbody tr").count(), 20);
    await page.getByRole("link", { name: "Next" }).click();
    await page.getByText("Workspace 21", { exact: true }).waitFor();
    await page.setViewportSize({ width: 360, height: 800 });
    await page.getByRole("button", { name: "العربية" }).click();
    await page.getByRole("heading", { name: "المؤسسات" }).waitFor();
    await page.getByRole("link", { name: "السابق" }).click();
    await page.getByText("Workspace 1", { exact: true }).waitFor();
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.getByRole("button", { name: "English" }).click();
    await page.getByRole("heading", { name: "Organizations" }).waitFor();
    bootstrap("revoke", "directory.view");
    assert.equal((await page.reload()).status(), 403);
    await page.goto("/staff");
    assert.equal(await organizations.count(), 0);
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
    bootstrap("grant", "staff.access", "directory.view");
    await page.reload();
    await organizations.waitFor();
    bootstrap("revoke", "--all");
    await page.reload();
    await page.waitForURL("**/staff/login");
    bootstrap("grant", "directory.view", "staff.access");
    await login();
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
    assert.equal(
      (await owner.request.get("/staff/organizations")).status(),
      403,
    );
    await owner.goto("/staff");
    await owner.waitForURL("**/staff/login");
    await checkLanguage(owner);
    console.log(
      "Organization permissions, paging, staff layouts, navigation, theme, mobile RTL, CSRF rejection, logout, reload, disable and owner denial passed through Nginx.",
    );
  } finally {
    await browser.close();
  }
}

journey().finally(() => compose(["down"]));
