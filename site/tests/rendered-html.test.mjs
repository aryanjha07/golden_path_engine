import assert from "node:assert/strict";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request("http://localhost/", { headers: { accept: "text/html" } }),
    { ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) } },
    { waitUntil() {}, passThroughOnException() {} },
  );
}

test("server-renders the Golden Path product surface", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(html, /Golden Path Engine/);
  assert.match(html, /Describe the service/);
  assert.match(html, /Keep the guardrails/);
  assert.match(html, /READY FOR REVIEW/);
  assert.match(html, /Policy evaluation/);
  assert.doesNotMatch(html, /codex-preview|Your site is taking shape|react-loading-skeleton/);
});

test("publishes product-specific social metadata", async () => {
  const html = await (await render()).text();
  assert.match(html, /og\.png/);
  assert.match(html, /Natural-language infrastructure planning/);
  assert.match(html, /summary_large_image/);
});
