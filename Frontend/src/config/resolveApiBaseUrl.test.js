import test from "node:test";
import assert from "node:assert/strict";
import { resolveApiBaseUrl } from "./resolveApiBaseUrl.js";

test("local development ignores an HTTPS API override and uses the Vite proxy", () => {
  assert.equal(
    resolveApiBaseUrl(true, "https://127.0.0.1:8000"),
    "/"
  );
});

test("local development uses the same-origin proxy when no override is set", () => {
  assert.equal(resolveApiBaseUrl(true, ""), "/");
});

test("production keeps an explicitly configured API origin", () => {
  assert.equal(
    resolveApiBaseUrl(false, "https://api.example.com"),
    "https://api.example.com"
  );
});

test("production defaults to same-origin when no API origin is configured", () => {
  assert.equal(resolveApiBaseUrl(false, undefined), "/");
});
