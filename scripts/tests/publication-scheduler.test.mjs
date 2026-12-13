import { test } from "node:test";
import assert from "node:assert/strict";
import handler, { config } from "../../netlify/functions/publication-scheduler.mjs";

const production = {
  site: { id: "e5ae9eeb-01ec-4b37-90ad-2f4b3877a7d6" },
  deploy: { context: "production", published: true },
};
const keys = ["PUBLICATION_CRON_ENABLED", "PUBLICATION_GITHUB_TOKEN", "PUBLICATION_CRON_DRY_RUN"];

function setup(t) {
  const old = Object.fromEntries(keys.map(key => [key, process.env[key]]));
  t.after(() => {
    for (const key of keys) {
      if (old[key] === undefined) delete process.env[key];
      else process.env[key] = old[key];
    }
  });
  process.env.PUBLICATION_CRON_ENABLED = "true";
  process.env.PUBLICATION_GITHUB_TOKEN = "test-token";
  delete process.env.PUBLICATION_CRON_DRY_RUN;
  const calls = t.mock.method(globalThis, "fetch", async () => Response.json({ workflow_run_id: 123 }));
  const logs = t.mock.method(console, "log", () => {});
  return { calls, logs };
}

test("schedule runs every fifteen minutes", () => {
  assert.equal(config.schedule, "7,22,37,52 * * * *");
});

test("disabled by default or explicit false", async t => {
  const { calls } = setup(t);
  delete process.env.PUBLICATION_CRON_ENABLED;
  await handler(null, production);
  process.env.PUBLICATION_CRON_ENABLED = "false";
  await handler(null, production);
  assert.equal(calls.mock.callCount(), 0);
});

test("rejects other sites, branch deploys, previews and unpublished deploys", async t => {
  const { calls } = setup(t);
  for (const context of [undefined, { ...production, site: { id: "draft" } },
    { ...production, deploy: { context: "branch-deploy", published: true } },
    { ...production, deploy: { context: "deploy-preview", published: true } },
    { ...production, deploy: { context: "production", published: false } }]) {
    await handler(null, context);
  }
  assert.equal(calls.mock.callCount(), 0);
});

test("requires a token", async t => {
  const { calls } = setup(t);
  delete process.env.PUBLICATION_GITHUB_TOKEN;
  await assert.rejects(handler(null, production), /TOKEN is missing/);
  assert.equal(calls.mock.callCount(), 0);
});

test("dispatches only main, defaults to dry-run and logs the run URL", async t => {
  const { calls, logs } = setup(t);
  await handler(null, production);
  assert.equal(calls.mock.callCount(), 1);
  const [url, options] = calls.mock.calls[0].arguments;
  assert.equal(url, "https://api.github.com/repos/zzamboni/zzamboni.org/actions/workflows/scheduled-publication.yml/dispatches");
  assert.equal(options.method, "POST");
  assert.equal(options.headers.Authorization, "Bearer test-token");
  assert.equal(options.headers["X-GitHub-Api-Version"], "2026-03-10");
  assert.equal(options.redirect, "error");
  assert.deepEqual(JSON.parse(options.body), { ref: "main", inputs: { dry_run: true } });
  const output = JSON.stringify(logs.mock.calls.map(c => c.arguments));
  assert.match(output, /actions\/runs\/123/);
  assert.doesNotMatch(output, /test-token/);
});

test("explicit false enables live publication", async t => {
  const { calls } = setup(t);
  process.env.PUBLICATION_CRON_DRY_RUN = "false";
  await handler(null, production);
  assert.deepEqual(JSON.parse(calls.mock.calls[0].arguments[1].body), { ref: "main", inputs: { dry_run: false } });
});

test("HTTP failure is sanitized and not retried", async t => {
  const { calls } = setup(t);
  calls.mock.mockImplementation(async () => new Response("test-token", { status: 403 }));
  await assert.rejects(handler(null, production), /^Error: GitHub dispatch rejected \(HTTP 403\)$/);
  assert.equal(calls.mock.callCount(), 1);
});

test("network failure is sanitized and not retried", async t => {
  const { calls } = setup(t);
  calls.mock.mockImplementation(async () => { throw new Error("test-token"); });
  await assert.rejects(handler(null, production), /dispatch request failed or timed out/);
  assert.equal(calls.mock.callCount(), 1);
});

test("accepted response without run details is not retried", async t => {
  const { calls, logs } = setup(t);
  calls.mock.mockImplementation(async () => new Response(null, { status: 204 }));
  await handler(null, production);
  assert.equal(calls.mock.callCount(), 1);
  assert.match(JSON.stringify(logs.mock.calls.map(c => c.arguments)), /run ID unavailable/);
});
