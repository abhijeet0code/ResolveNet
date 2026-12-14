import test from "node:test";
import assert from "node:assert/strict";
import {
  resolveApiBaseUrl,
  resolveDevProxyTarget,
} from "./resolveApiBaseUrl.js";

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

test("local Vite proxy defaults to Django over HTTP", () => {
  assert.equal(resolveDevProxyTarget(""), "http://127.0.0.1:8000");
});

test("local Vite proxy accepts an HTTP loopback target", () => {
  assert.equal(
    resolveDevProxyTarget("http://localhost:8000/"),
    "http://localhost:8000"
  );
});

test("local Vite proxy rejects HTTPS targets before they reach Django", () => {
  assert.throws(
    () => resolveDevProxyTarget("https://127.0.0.1:8000"),
    /only accepts HTTP on loopback/
  );
});

test("local Vite proxy rejects non-loopback targets", () => {
  assert.throws(
    () => resolveDevProxyTarget("http://192.168.1.10:8000"),
    /only accepts HTTP on loopback/
  );
});

test("local Vite proxy rejects malformed targets with an actionable error", () => {
  assert.throws(
    () => resolveDevProxyTarget("not-a-url"),
    /must be an HTTP loopback URL/
  );
});
