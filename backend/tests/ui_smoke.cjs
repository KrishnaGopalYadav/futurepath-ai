const { chromium } = require("../../frontend/node_modules/playwright");

async function main() {
  const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage();
  page.setDefaultTimeout(30000);
  const failures = [];
  page.on("pageerror", error => failures.push(error.message));

  const suffix = String(Date.now());
  const username = `ci_ui_${suffix}`;
  const email = `ci-ui-${suffix}@example.com`;
  const password = "Browser-Smoke-Password-2026";

  try {
    await page.goto("http://localhost:3000/register", { waitUntil: "domcontentloaded" });
    await page.getByLabel("Username").fill(username);
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByLabel("Confirm password").fill(password);
    await page.getByRole("button", { name: /Create account/ }).click();
    await page.waitForURL("**/welcome");
    await page.getByRole("heading", { name: new RegExp(`Welcome, ${username}`) }).waitFor();

    await page.getByLabel("Headline").fill("Browser smoke-test profile");
    await page.getByRole("button", { name: /Save career profile/ }).click();
    await page.getByRole("button", { name: "Confirm reviewed profile" }).click();
    await page.getByText("Profile confirmed ✓").waitFor();

    await page.getByRole("link", { name: "Target role analysis" }).click();
    await page.waitForURL("**/target-roles");
    await page.getByRole("heading", { name: "Understand your role gap." }).waitFor();

    await page.getByLabel("New target role title").fill("QA Automation Engineer");
    await page.getByRole("button", { name: /Create target role/ }).click();
    await page.getByLabel("Source label (optional)").fill("Browser smoke job");
    await page.getByLabel("Paste job description").fill(
      "Requirements\n- Python experience required\n- Familiarity with internal platform Zeta"
    );
    await page.getByRole("button", { name: /Extract requirements/ }).click();
    await page.getByText("python", { exact: true }).waitFor();
    await page.getByRole("button", { name: /Compare with my confirmed profile/ }).click();
    await page.getByRole("heading", { name: "Your evidence-backed match" }).waitFor();
    await page.getByText("missing", { exact: true }).waitFor();
    await page.getByText("unknown", { exact: true }).waitFor();

    if (failures.length) throw new Error(`Browser page errors: ${failures.join("; ")}`);
    process.stdout.write("BROWSER UI PASS: registration, profile save/confirmation, target-role creation, JD extraction and assessment.\n");
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});
