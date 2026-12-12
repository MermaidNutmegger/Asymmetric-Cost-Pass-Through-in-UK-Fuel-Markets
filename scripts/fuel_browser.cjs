// Browser runner for the public CSV link. No account or API credentials.
// Install the locked Playwright dependency as described in docs/COLLECTION.md.
const { chromium } = require("playwright");
const { readFile } = require("node:fs/promises");

// Emit only a fixed error category. Browser errors may include a signed URL.
let stage = "browser";
let status;
async function download() {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const page = await browser.newPage({ timezoneId: "Europe/London", locale: "en-GB" });
    stage = "navigation";
    page.on("response", response => {
      if (response.request().isNavigationRequest() && response.status() >= 400) {
        status = response.status();
      }
    });
    const result = await page.goto(process.argv[2], { waitUntil: "domcontentloaded" });
    if (!result?.ok()) throw new Error("Portal refused the request");
    stage = "publication";
    const label = page.getByText(/The CSV file was last updated on \d/);
    await label.waitFor();
    const publication = await label.innerText();
    stage = "download";
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      page.getByText("Download the CSV file", { exact: true }).click(),
    ]);
    // Only the public time label and CSV cross the process boundary.
    if (publication !== await label.innerText()) throw new Error("Release changed");
    const stamp = publication.match(/\d{1,2} [A-Za-z]+ \d{4} at \d{2}:\d{2} [AP]M/);
    if (!stamp) throw new Error("Missing publication time");
    process.stdout.write(stamp[0] + "\n");
    process.stdout.write(await readFile(await file.path()));
  } finally {
    await browser.close();
  }
}

download().catch(() => {
  console.error(status ? "HTTP " + status : stage);
  process.exitCode = 1;
});
