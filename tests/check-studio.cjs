// Run against an already started local Studio. Playwright is a test-only dependency.
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { chromium, firefox, webkit } = require("playwright");

async function checkRendering(page, root) {
  const download = page.locator("#downloadBtn");
  const preset = page.locator("#preset");
  const status = page.locator("#status");
  const requests = [];
  let release;
  const wait = new Promise(resolve => { release = resolve; });

  // Keep a real frame on screen, then hold the next response across user edits.
  await page.waitForFunction(() => document.querySelector("#preview").naturalWidth === 640,
    null, {timeout: 120000});
  const previous = await page.locator("#preview").getAttribute("src");
  const smallFrame = async key => {
    const url = new URL("/api/render", root);
    url.search = new URLSearchParams({preset:key, width:"160", height:"90"});
    const response = await page.request.get(url.href);
    assert.equal(response.status(), 200);
    return response.json();
  };
  const first = await smallFrame("polar-quasar");
  const last = await smallFrame("einstein-ring");
  assert.notEqual(first.image_b64, last.image_b64);
  let mode = "success";
  await page.route(root.origin + "/api/render?*", async route => {
    requests.push(new URL(route.request().url()).searchParams);
    if (requests.length === 1) {
      await wait;
      return route.fulfill({json:first});
    }
    if (mode === "error") return route.fulfill({status:503, body:"Unavailable"});
    if (mode === "broken") return route.fulfill({json:{...last, image_b64:"AAAA"}});
    if (mode === "wrong preset") return route.fulfill({json:first});
    if (mode === "interrupted") return route.abort();
    return route.fulfill({json:last});
  });
  const started = page.waitForRequest(req => new URL(req.url()).pathname === "/api/render");
  await preset.selectOption("polar-quasar");
  assert.equal(await page.locator("#inc").inputValue(), "18");
  assert.ok(await page.locator("#diskNote").isHidden());
  await started;
  try {
    assert.ok(await download.isDisabled(), "download must wait for the selected preset");
    await page.evaluate(() => {
      const slider = document.querySelector("#temp");
      for (let i = 0; i < 50; i++) {
        slider.value = 5000 + 100 * i;
        slider.dispatchEvent(new Event("input", {bubbles:true}));
      }
    });
    // Allow a full debounce interval to pass while the original render is busy.
    await page.waitForTimeout(400);
    await preset.selectOption("einstein-ring");
    assert.ok(await page.locator("#diskNote").isVisible());
    await page.waitForTimeout(200);
    assert.equal(requests.length, 1, "Only one request may run at a time");
    assert.equal(await page.locator("#preview").getAttribute("src"), previous);
  } finally {
    release();
  }
  await page.waitForFunction(() => !document.querySelector("#downloadBtn").disabled);
  assert.equal(requests.length, 2);
  assert.equal(requests[1].get("preset"), last.preset);
  assert.equal(requests[1].get("temp"), "5500");
  assert.equal(await page.locator("#preview").getAttribute("src"), "data:image/png;base64," + last.image_b64);
  assert.ok((await page.locator("#metricsBox").innerText()).includes(last.metrics.r_horizon.toFixed(3)));

  for (const failure of ["error", "broken", "wrong preset", "interrupted"]) {
    mode = failure;
    const disabled = await page.evaluate(() => {
      document.querySelector("#doppler").click();
      return document.querySelector("#downloadBtn").disabled;
    });
    assert.ok(disabled, "Disable export immediately, including during debounce");
    await page.waitForFunction(() => document.querySelector("#status").textContent.includes("failed"));
    assert.ok(await download.isDisabled());
    assert.equal(await page.locator(".viewport").getAttribute("aria-busy"), "false");
    assert.equal(await page.locator("#preview").getAttribute("src"), "data:image/png;base64," + last.image_b64);
    mode = "success";
    await page.locator("#renderBtn").click();
    await page.waitForFunction(() => !document.querySelector("#downloadBtn").disabled);
    assert.equal(requests.at(-1).toString(), requests.at(-2).toString(), "Retry after " + failure);
    assert.match(await status.innerText(), /Rendered/);
  }
  assert.equal(requests.length, 10);
  const saved = page.waitForEvent("download");
  await download.click();
  const png = await saved;
  assert.equal(png.suggestedFilename(), "kerrlens-einstein-ring.png");
  assert.deepEqual(await readFile(await png.path()), Buffer.from(last.image_b64, "base64"));
  console.log("50 slider inputs, latest preset, four failures, retry and confirmed PNG");
}

async function main() {
  const root = new URL(process.argv[2]);
  assert.equal(root.protocol, "http:");
  assert.equal(root.hostname, "127.0.0.1");
  const type = { chromium, firefox, webkit }[process.env.STUDIO_BROWSER || "chromium"];
  assert.ok([chromium, firefox, webkit].includes(type));
  const browser = await type.launch(type === chromium ? {executablePath:process.env.CHROMIUM_PATH} : {});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.route("**/*", route =>
      new URL(route.request().url()).origin === root.origin ? route.continue() : route.abort());
    await page.goto(root.href, {waitUntil:"domcontentloaded"});
    await page.waitForLoadState("networkidle", {timeout:12000}).catch(() => {});
    for (const width of [1280, 900, 800, 768, 420, 390, 360, 320]) {
      await page.setViewportSize({width, height: 800});
      await page.evaluate(() => new Promise(resolve =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const layout = await page.evaluate(() => {
        const controls = Array.from(document.querySelectorAll("button,select,input,textarea"))
          .filter(item => item.offsetWidth && item.offsetHeight);
        return {
          page: document.documentElement.scrollWidth,
          count: controls.length,
          outside: controls.filter(item => {
            const box = item.getBoundingClientRect();
            return box.left < -1 || box.right > window.innerWidth + 1;
          }).map(item => item.id || item.textContent.trim().slice(0, 40))
        };
      });
      assert.ok(layout.count > 0, "No controls rendered");
      assert.equal(layout.page, width, "Unexpected horizontal page scroll at " + width);
      assert.deepEqual(layout.outside, [], "Offscreen controls at " + width);
    }
    const unlabelled = await page.locator("input,select,textarea").evaluateAll(fields =>
      fields.filter(field => field.type !== "hidden" && !field.labels?.length &&
        !field.getAttribute("aria-label") && !field.getAttribute("aria-labelledby"))
        .map(field => field.id || field.tagName));
    assert.deepEqual(unlabelled, [], "Missing label");
    assert.deepEqual(errors, []);
    const schemes = await page.locator("select").evaluateAll(fields =>
      fields.map(field => getComputedStyle(field).colorScheme));
    assert.ok(schemes.length > 0, "Expected a native menu");
    assert.ok(schemes.every(s => s.split(" ").includes("dark")),
      "Use a dark native menu background with the light Studio text");
    await checkRendering(page, root);
    assert.deepEqual(errors, []);
    console.log("Studio passed at eight widths");
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
