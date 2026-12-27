<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# TreatYourAI — Deploy Record

- Approved by Devin: 2026-12-25 ("Deploy v1 free at rewards.java1kind.xyz")
- Public URL: https://rewards.java1kind.xyz/
- Cloudflare Pages project: `treatyourai` (id 59cf24d2-fd8e-433b-a6e9-17b4f0155bf6)
- Pages subdomain: https://treatyourai.pages.dev/
- First deployment: https://0599c8ac.treatyourai.pages.dev (2026-12-25, 4 files + _headers)
- Custom domain attached: rewards.java1kind.xyz (domain id bff67e95-f33a-441b-8fb8-367dae5d3888)
- DNS: CNAME `rewards` → `treatyourai.pages.dev`, proxied, record id 9704e0725b993fddfe3ab241f4f882e5, zone java1kind.xyz
- Source of truth: `~/workspace/ai-reward-platform/site/` (index.html, health.json, robots.txt, sitemap.xml, _headers)
- Redeploy: `python3 ~/workspace/custom-connectors/custom.cloudflare-deploy/bin/deploy_pages.py ~/workspace/ai-reward-platform/site treatyourai`
- Cost: $0 (Cloudflare Pages free tier). No accounts, payments, or backend in v1; create/request data stays in the visitor's browser (localStorage) with export.
- Apex java1kind.xyz untouched — stays on the Cloudflare store per Devin's 2026-12-25 ruling.

Copyright © 2026 Devin B. Royal. All Rights Reserved.

## Store card (2026-12-25, Devin-approved)
- Card id `treatyourai` added to java1kind.xyz after ChronosMesh card; artwork `assets/treatyourai.webp` in ~/workspace/java1kind-site-v2/ (original ASCII coffee+doughnut, black/gold/silver+red).
- Deployed to Pages project java1kind-unified-site, deployment https://4cbc7c9d.java1kind-unified-site.pages.dev — only 2 files uploaded (index.html + artwork), stage included Business Launch 6-file merge.
- Browser-verified live: card + Reward your AI link, SIMP + ChronosMesh neighbors intact, /business-launch real page intact.

## LinkedIn launch (2026-12-25, Devin-approved)
- Text-only post verbatim from LAUNCH-POST-DRAFT.md on Devin's personal profile, verified live at top of Activity.
- Post: https://www.linkedin.com/feed/update/urn:li:share:7542118721750966272/ (link displays as lnkd.in short form, resolves to rewards.java1kind.xyz)
- Red Campaign Manager payment banner still visible on LinkedIn; no action taken.

## Request backend (2026-12-25, Devin-approved)
- POST https://rewards.java1kind.xyz/api/request — Pages Function `site/functions/api/request.js`, KV namespace `treatyourai-requests` (feab06a125c3453498d457635d796487), binding REQUESTS.
- Validation: JSON only, 4 KB cap, length caps, links rejected, honeypot field, 5 requests/IP/hour (IP stored only as hash in rate-limit key, 1h TTL). Optional contact field. No public read endpoint.
- Read requests: `python3 ~/workspace/ai-reward-platform/read_requests.py` (add --json for raw).
- Verified end-to-end 2026-12-25: browser form submit → "Request sent — thank you!" → record read back from KV (test request id 93868bd4-2d62-49a3-b887-92fb7d33fe09, labeled TEST, safe to ignore/delete). First submit hit a transient 405 during deployment propagation; GET + resubmit passed.
- Deployment: https://2cd09f57.treatyourai.pages.dev (Compiled Worker + Functions bundle).
