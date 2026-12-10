// End-to-end: preset -> run -> plots -> dirty state -> second run -> compare -> export -> failure -> keyboard -> mobile.
// Plotted values are checked against the API's arrays at sampled coordinates. The backend test
// (backend/tests/test_api.py) checks those arrays against fields.npz, so the chain plot -> file is covered.

import { expect, Page, test } from "@playwright/test";
import { mkdirSync } from "node:fs";

const SHOTS = "../results/milestone3/screenshots";
mkdirSync(SHOTS, { recursive: true });

function decode(b64: string): Float32Array {
  const buf = Buffer.from(b64, "base64");
  return new Float32Array(buf.buffer, buf.byteOffset, buf.byteLength / 4);
}

async function setNumber(page: Page, id: string, value: string) {
  const el = page.locator(`#${id}`);
  await el.fill(value);
  await el.blur();
}

async function runAndWait(page: Page) {
  const before = page.url();
  await page.getByTestId("run-button").click();
  await expect(page).not.toHaveURL(before, { timeout: 60_000 });
  await expect(page.getByTestId("run-state")).toHaveText("Showing current settings", { timeout: 60_000 });
  return new URL(page.url()).searchParams.get("run")!;
}

test("studio: preset to run to plots, compare and export", async ({ page, request }) => {
  await page.goto("/studio");
  await expect(page.getByRole("heading", { name: "No run on screen yet" })).toBeVisible();
  await expect(page.locator("#preset")).toHaveValue("fig5b_reference");

  // 1. run the reference preset
  const runA = await runAndWait(page);
  expect(runA).toMatch(/^[0-9a-f]{16}$/);
  await expect(page.getByTestId("metric-peaks")).toHaveText(/^3 /);           // V7 reference: 3 bands
  await expect(page.getByTestId("kymograph").locator(".main-svg").first()).toBeVisible();
  await expect(page.getByTestId("digit-ray").locator('rect[fill="#B4782F"]')).toHaveCount(3);

  // 2. plotted values == API values at sampled coordinates (kymograph z and profile y)
  const api = await (await request.get(`/api/runs/${runA}/results`)).json();
  const F = api.t.length, n = api.n_x;
  const g = decode(api.series.GDF5_mRNA);
  const plotted = await page.getByTestId("kymograph").evaluate((el: any) => ({ z: el.data[0].z, y: el.data[0].y }));
  expect(plotted.y).toEqual(api.t);
  for (const [k, i] of [[0, 5], [Math.floor(F / 2), 40], [F - 1, 100], [F - 1, n - 1]]) {
    const v = g[k * n + i];
    const p = plotted.z[k][i];
    if (Number.isNaN(v)) expect(p).toBeNull();                                // outside the digit: masked, not zero
    else expect(p).toBeCloseTo(v, 6);
  }
  const prof = await page.getByTestId("profiles").evaluate((el: any) => el.data.map((d: any) => ({ name: d.name, y: d.y })));
  const mRNA = prof.find((d: any) => d.name === "GDF5 mRNA (inferred)")!;
  let max = 0;
  for (const v of g) if (Number.isFinite(v) && v > max) max = v;
  expect(mRNA.y[60]).toBeCloseTo(g[(F - 1) * n + 60] / max, 5);                 // normalised display is labelled as such
  await page.screenshot({ path: `${SHOTS}/desktop_studio_reference.png`, fullPage: true });

  // 3. baseline, then a parameter change marks the display stale until rerun
  await page.getByRole("button", { name: "Set as baseline" }).click();
  await setNumber(page, "f-mu_N", "4");
  await expect(page.getByTestId("run-state")).toHaveText("Settings changed, not run");
  await expect(page.getByTestId("stale-notice")).toContainText(runA);
  const runB = await runAndWait(page);
  expect(runB).not.toBe(runA);
  await expect(page.getByTestId("metric-peaks")).toHaveText(/^4 /);           // Fig. 5B shorter wavelength: +1 band
  await expect(page.getByText(/This run changes mu_N/).first()).toBeVisible();

  // 4. keyboard: scrubber responds to arrow keys
  const before = await page.getByTestId("t-readout").textContent();
  await page.getByTestId("scrubber").focus();
  await page.keyboard.press("Home");
  await expect(page.getByTestId("t-readout")).not.toHaveText(before!);
  await expect(page.getByTestId("t-readout")).toContainText("t = 0");
  await page.keyboard.press("End");

  // 5. identical settings are reused, and labelled as reused
  await page.getByTestId("run-button").click();
  await expect(page.getByText(/were run before, so the stored result/)).toBeVisible({ timeout: 30_000 });

  // 6. export package
  const href = await page.getByTestId("export-link").getAttribute("href");
  const zip = await request.get(href!);
  expect(zip.status()).toBe(200);
  expect(zip.headers()["content-type"]).toBe("application/zip");
  expect((await zip.body()).subarray(0, 2).toString()).toBe("PK");

  // 7. compare with baseline
  await page.getByRole("link", { name: "Compare with baseline" }).click();
  await expect(page).toHaveURL(new RegExp(`/compare\\?a=${runA}&b=${runB}`));
  const bandsRow = page.getByTestId("compare-metrics").getByRole("row", { name: /^bands/ });
  await expect(bandsRow).toContainText("3");
  await expect(bandsRow).toContainText("4");
  await expect(page.getByRole("cell", { name: "mu_N", exact: true })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/desktop_compare.png`, fullPage: true });

  // 8. experiment log lists both runs
  await page.goto("/log");
  await expect(page.getByTestId("run-table").getByRole("link", { name: runA })).toBeVisible();
  await expect(page.getByTestId("run-table").getByRole("link", { name: runB })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/desktop_log.png`, fullPage: true });
});

test("studio: numerical failure and rejected settings are reported", async ({ page }) => {
  await page.goto("/studio");
  await expect(page.getByTestId("run-button")).toBeVisible();
  // out-of-range value: blocked in the browser with the API's bound
  await setNumber(page, "f-k_on", "500");
  await expect(page.getByText("Allowed 0 to 200")).toBeVisible();
  await expect(page.getByTestId("run-button")).toBeDisabled();
  // in range but numerically unstable for explicit reaction steps: the run fails and says why
  await setNumber(page, "f-k_on", "200");
  await setNumber(page, "f-k_off", "200");
  await setNumber(page, "f-dt", "0.05");
  await page.getByTestId("run-button").click();
  const alert = page.locator(".notice.error[role=alert]");
  await expect(alert).toContainText("The run failed", { timeout: 60_000 });
  await expect(alert).toContainText("non-finite");
  await expect(alert).toContainText("Nothing was stored as a result");
});

test("network: node and edge details carry sources", async ({ page }) => {
  await page.goto("/network");
  await page.locator(".react-flow__node", { hasText: "NOG" }).filter({ hasText: "protein" }).first().click();
  await expect(page.getByRole("heading", { name: "NOG", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "pSMAD inhibits NOG mRNA" }).first().click();
  await expect(page.locator(".net-detail").getByText(/S-02 S2, Eq. 18/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/desktop_network.png`, fullPage: true });
});

test("mobile layout and landing", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Launch the simulation lab" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/desktop_landing.png`, fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.getByRole("link", { name: "Launch the simulation lab" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/mobile_landing.png`, fullPage: true });
  await page.goto("/studio");
  await runAndWait(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);                                    // no horizontal scrolling
  await page.screenshot({ path: `${SHOTS}/mobile_studio.png`, fullPage: true });
});

// ------------------------------------------------------------------ Milestone 4

const SHOTS4 = "../results/milestone4/screenshots";
mkdirSync(SHOTS4, { recursive: true });

test("atlas: sourced cladogram, evidence labels and honest gaps", async ({ page, request }) => {
  const atlas = await (await request.get("/api/atlas")).json();
  await page.goto("/atlas");
  await expect(page.getByTestId("cladogram").locator(".leaf")).toHaveCount(6);
  // every trait cell in the table carries one evidence label and matches the API
  const table = page.getByTestId("trait-table");
  await expect(table.locator("tbody td")).toHaveCount(atlas.traits.length * atlas.species.length);
  await expect(table.locator("tbody td .ev")).toHaveCount(atlas.traits.length * atlas.species.length);
  for (const sp of atlas.species.filter((s: any) => s.status === "extinct")) {
    expect(sp.traits.model.value).toMatch(/^Not modelled/);                 // no model-derived claims for extinct taxa
  }
  // unknowns stay visible as "Unknown" rather than being hidden or filled in
  const unknown = atlas.species.flatMap((s: any) => Object.values(s.traits)).filter((c: any) => c.evidence === "unknown").length;
  expect(unknown).toBeGreaterThan(0);
  await expect(table.locator("tbody td .ev", { hasText: "Unknown" })).toHaveCount(unknown);
  // selecting a tip updates the species card
  await page.getByTestId("leaf-alligator").click();
  await expect(page.getByTestId("species-card")).toContainText("Crocodilian: an archosaur, not a dinosaur");
  await page.getByTestId("leaf-alligator").press("Enter");
  // a citation opens with its verification level
  await page.getByLabel("Source S-08, Description, pes").click();
  const card = page.locator("details.cite[open] .cite-card");
  await expect(card).toHaveCount(1);
  await expect(card).toContainText("Rauhut OWM");
  await expect(card).toContainText("full text read (Europe PMC XML)");
  await page.screenshot({ path: `${SHOTS4}/desktop_atlas.png`, fullPage: true });
});

test("library: science vs fiction cites every point", async ({ page, request }) => {
  const lib = await (await request.get("/api/library")).json();
  await page.goto("/library");
  for (const t of lib.science_vs_fiction) await expect(page.getByTestId(`svf-${t.id}`)).toBeVisible();
  for (const t of lib.science_vs_fiction) for (const p of t.points) expect(p.sources.length > 0 || p.own).toBeTruthy();
  await expect(page.getByTestId("source-table").locator("tbody tr")).toHaveCount(lib.manifest.length);
  await page.screenshot({ path: `${SHOTS4}/desktop_library.png`, fullPage: true });
});

test("study: heatmap equals stored summary; a re-run matches the stored run", async ({ page, request }) => {
  const study = await (await request.get("/api/studies/study_v1")).json();
  await page.goto("/study");
  await expect(page.getByTestId("precomputed-note")).toContainText("Precomputed results, not live simulations");
  await expect(page.getByTestId("q2-heatmap").locator(".main-svg").first()).toBeVisible();
  const z = await page.getByTestId("q2-heatmap").evaluate((el: any) => el.data[0].z);
  for (const c of study.q2.cells) {
    const i = study.q2.T_grow.indexOf(c.T_grow), j = study.q2.v.indexOf(c.v);
    expect(z[i][j]).toBe(c.modal_bands);
  }
  await page.getByText("Show the grid as a table").click();
  await page.getByTestId("q2-0.8-54").click();
  const insp = page.getByTestId("study-inspector");
  await expect(insp).toContainText("v = 0.8, T_grow = 54");
  const row = study.rows.find((r: any) => r.study === "Q2" && r.v === 0.8 && r.T_grow === 54 && r.seed === 3);
  await page.getByTestId(`rerun-${row.index}`).click();
  await expect(page.getByTestId(`study-row-${row.index}`)).toContainText("matches", { timeout: 60_000 });
  await expect(page.getByTestId(`study-row-${row.index}`).getByRole("link", { name: row.run_id })).toBeVisible();
  // follow-up studies: verdicts and plotted values equal the stored summaries
  const fu = await (await request.get("/api/studies/study_v1/follow-ups")).json();
  const sec = page.getByTestId("follow-ups");
  await expect(sec).toContainText("precomputed results");
  for (const p of fu.study_v2.predictions) {
    const want = p.holds === true ? "holds" : p.holds === false ? "does not hold" : "not evaluable";
    await expect(page.getByTestId(`v2-${p.id}`)).toContainText(want);
  }
  const y = await page.getByTestId("v2-plot").evaluate((el: any) => el.data[0].y);
  expect(y).toEqual(fu.study_v2.routes.find((r: any) => r.factor === "fraction_tip").levels.map((l: any) => l.commit_spacing));
  await page.getByLabel("Route to an extra band").selectOption("mu_N");
  await expect.poll(() => page.getByTestId("v2-plot").evaluate((el: any) => el.data[0].y))
    .toEqual(fu.study_v2.routes.find((r: any) => r.factor === "mu_N").levels.map((l: any) => l.commit_spacing));
  await expect(page.getByTestId("sensitivity-table").locator("tbody tr")).toHaveCount(fu.numerics_sensitivity.variants.length);
  await page.screenshot({ path: `${SHOTS4}/desktop_study.png`, fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/study", "/atlas", "/library"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, path).toBeLessThanOrEqual(1);
    await page.screenshot({ path: `${SHOTS4}/mobile_${path.slice(1)}.png`, fullPage: true });
  }
});
