// Copyright © 2026 Devin B. Royal. All Rights Reserved.
// TreatYourAI reward-request backend: POST /api/request
// Stores validated requests in the REQUESTS KV namespace.
// No public read endpoint — requests are read by the owner via the
// Cloudflare API (see read_requests.py in the project folder).

function json(body, status) {
  return new Response(JSON.stringify(body), {
    status: status || 200,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

function clean(value, max) {
  if (typeof value !== "string") return "";
  return value.replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, max);
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function onRequestPost(context) {
  const { request, env } = context;
  if (!env.REQUESTS) return json({ ok: false, error: "storage_unavailable" }, 503);

  const contentType = request.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return json({ ok: false, error: "expected_json" }, 415);
  }
  const raw = await request.text();
  if (raw.length > 4096) return json({ ok: false, error: "too_large" }, 413);

  let data;
  try { data = JSON.parse(raw); } catch { return json({ ok: false, error: "bad_json" }, 400); }

  // Honeypot: real visitors never fill this hidden field.
  if (clean(data.website, 100)) return json({ ok: true, id: "received" }, 202);

  const what = clean(data.what, 160);
  const occasion = clean(data.for, 160);
  const contact = clean(data.contact, 120);
  if (what.length < 3) return json({ ok: false, error: "describe_the_reward" }, 400);
  if (/(https?:\/\/|www\.)/i.test(what + " " + occasion)) {
    return json({ ok: false, error: "links_not_allowed" }, 400);
  }

  // Rate limit: max 5 requests per IP per hour (IP stored only as a hash).
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const hour = new Date().toISOString().slice(0, 13);
  const rlKey = "rl:" + hour + ":" + (await sha256Hex(ip)).slice(0, 24);
  const count = parseInt((await env.REQUESTS.get(rlKey)) || "0", 10);
  if (count >= 5) return json({ ok: false, error: "rate_limited" }, 429);
  await env.REQUESTS.put(rlKey, String(count + 1), { expirationTtl: 3700 });

  const id = crypto.randomUUID();
  const record = {
    id,
    what,
    for: occasion,
    contact,
    status: "new",
    received_at: new Date().toISOString(),
    country: (request.cf && request.cf.country) || null,
  };
  await env.REQUESTS.put("req:" + record.received_at + ":" + id, JSON.stringify(record));
  return json({ ok: true, id }, 201);
}

export async function onRequestGet() {
  return json({ ok: true, service: "treatyourai-requests", method: "POST /api/request" });
}
// Copyright © 2026 Devin B. Royal. All Rights Reserved.
