// Copyright © 2026 Devin B. Royal. All Rights Reserved.
/* TreatYourAI platform dashboard — vanilla JS, no external assets, works offline
 * except for same-origin API calls under /v1 (and /health).
 * Honest framing: recognition, feedback, and evaluation are separate. A reward
 * never grants privileges, certifies correctness, or changes model weights.
 * All user/API data is rendered via textContent — never innerHTML. */
"use strict";

/* ---------------- State ---------------- */
// Token lives in sessionStorage only (cleared when the tab closes), never localStorage.
var TOKEN_KEY = "tya_token";
var ORG_KEY = "tya_org_id";
var state = {
  user: null,
  organizations: [],
  orgId: sessionStorage.getItem(ORG_KEY) || null,
  agents: [],
  rewards: [],
  section: "overview"
};
function getToken() { return sessionStorage.getItem(TOKEN_KEY); }
function setToken(t) {
  if (t) sessionStorage.setItem(TOKEN_KEY, t);
  else sessionStorage.removeItem(TOKEN_KEY);
}
function setOrgId(id) {
  state.orgId = id || null;
  if (id) sessionStorage.setItem(ORG_KEY, id);
  else sessionStorage.removeItem(ORG_KEY);
}
function currentOrg() {
  for (var i = 0; i < state.organizations.length; i++) {
    if (String(state.organizations[i].id) === String(state.orgId)) return state.organizations[i];
  }
  return state.organizations[0] || null;
}

/* ---------------- DOM helpers (textContent only) ---------------- */
function el(tag, cls, text) {
  var n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
function append(parent) {
  for (var i = 1; i < arguments.length; i++) {
    var c = arguments[i];
    if (c === null || c === undefined) continue;
    parent.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }
  return parent;
}
var uid = 0;
function field(labelText, input, hint) {
  var wrap = el("div", "field");
  if (!input.id) input.id = "f-" + (++uid);
  var lab = el("label", null, labelText);
  lab.htmlFor = input.id;
  append(wrap, lab, input);
  if (hint) append(wrap, el("div", "hint", hint));
  return wrap;
}
function textInput(attrs) {
  var i = el("input");
  i.type = (attrs && attrs.type) || "text";
  if (attrs) for (var k in attrs) if (k !== "type") i.setAttribute(k, attrs[k]);
  return i;
}
function textArea(attrs) {
  var t = el("textarea");
  if (attrs) for (var k in attrs) t.setAttribute(k, attrs[k]);
  return t;
}
function selectInput(options, value) {
  var s = el("select");
  options.forEach(function (o) {
    var opt = el("option", null, o.label);
    opt.value = o.value;
    if (value !== undefined && String(o.value) === String(value)) opt.selected = true;
    s.appendChild(opt);
  });
  return s;
}
function btn(label, cls, onClick) {
  var b = el("button", "btn" + (cls ? " " + cls : ""), label);
  b.type = "button";
  if (onClick) b.addEventListener("click", onClick);
  return b;
}
function submitBtn(label) {
  var b = el("button", "btn btn-primary", label);
  b.type = "submit";
  return b;
}
function badge(text, cls) { return el("span", "badge" + (cls ? " " + cls : ""), text); }
function statusBadge(status) {
  var cls = status === "active" ? "badge-ok" : status === "paused" ? "badge-warn"
    : status === "retired" || status === "revoked" ? "badge-red" : "";
  return badge(status || "—", cls);
}
function emptyState(text) { return el("div", "empty", text); }
function loadingEl(text) { return el("div", "loading", text || "Loading…"); }
function notice(text, red) {
  var n = el("div", "notice" + (red ? " notice-red" : ""));
  append(n, el("p", null, text));
  return n;
}
function card(title) {
  var c = el("div", "card");
  if (title) append(c, el("h2", null, title));
  return c;
}
function sectionHead(root, title, lede) {
  append(root, el("h1", null, title));
  if (lede) append(root, el("p", "lede", lede));
}
/* headers: [label]; rows: array of arrays of Node|string */
function table(headers, rows) {
  var wrap = el("div", "table-wrap");
  var t = el("table");
  var thead = el("thead"), htr = el("tr");
  headers.forEach(function (h) { append(htr, el("th", null, h)); });
  append(thead, htr); append(t, thead);
  var tbody = el("tbody");
  rows.forEach(function (r) {
    var tr = el("tr");
    r.forEach(function (cell) {
      var td = el("td");
      if (cell instanceof Node) td.appendChild(cell);
      else td.textContent = cell === null || cell === undefined || cell === "" ? "—" : String(cell);
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
  append(t, tbody); append(wrap, t);
  return wrap;
}
function fmtDate(v) {
  if (!v) return "—";
  var d = new Date(v);
  return isNaN(d.getTime()) ? String(v) : d.toLocaleString();
}
function fmtNum(v) {
  if (v === null || v === undefined) return "—";
  return typeof v === "number" ? v.toLocaleString() : String(v);
}
function shortId(v) {
  if (!v) return "—";
  var s = String(v);
  return s.length > 14 ? s.slice(0, 8) + "…" + s.slice(-4) : s;
}
function agentName(id) {
  for (var i = 0; i < state.agents.length; i++) {
    if (String(state.agents[i].id) === String(id)) return state.agents[i].name || shortId(id);
  }
  return shortId(id);
}
function agentOptions(includeAll) {
  var opts = includeAll ? [{ value: "", label: "All agents" }] : [];
  state.agents.forEach(function (a) { opts.push({ value: a.id, label: a.name || String(a.id) }); });
  return opts;
}

/* ---------------- Toasts ---------------- */
function toast(title, body, kind) {
  var box = document.getElementById("toasts");
  var t = el("div", "toast" + (kind ? " toast-" + kind : ""));
  t.setAttribute("role", kind === "error" ? "alert" : "status");
  append(t, el("div", "t-title", title));
  if (body) append(t, el("div", "t-body", body));
  box.appendChild(t);
  setTimeout(function () { if (t.parentNode) t.parentNode.removeChild(t); }, kind === "error" ? 9000 : 5000);
}
function toastError(err, fallbackTitle) {
  var msg = (err && err.message) ? err.message : String(err || "Request failed");
  var extra = err && err.correlation_id ? " (correlation_id: " + err.correlation_id + ")" : "";
  toast(fallbackTitle || "Something went wrong", msg + extra, "error");
}

/* ---------------- API ---------------- */
function api(path, options) {
  options = options || {};
  var headers = { "Accept": "application/json" };
  var token = getToken();
  if (token) headers["Authorization"] = "Bearer " + token;
  if (state.orgId) headers["X-Organization-Id"] = state.orgId;
  var init = { method: options.method || "GET", headers: headers };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  return fetch(path, init).then(function (res) {
    if (res.status === 204) return null;
    return res.text().then(function (text) {
      var data = null;
      if (text) { try { data = JSON.parse(text); } catch (e) { data = null; } }
      if (!res.ok) {
        var err = new Error(
          (data && data.error && data.error.message) ||
          ("Request failed (" + res.status + " " + res.statusText + ")"));
        err.status = res.status;
        err.code = data && data.error && data.error.code;
        err.correlation_id = data && data.correlation_id;
        if (res.status === 401 && getToken()) {
          // Session no longer valid — return to the sign-in screen.
          setToken(null); setOrgId(null);
          showAuth();
          toast("Session expired", "Please sign in again.", "error");
        }
        throw err;
      }
      return data;
    });
  }, function (netErr) {
    throw new Error("Network error — could not reach the API. " + (netErr && netErr.message || ""));
  });
}
function itemsOf(data) {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  return Array.isArray(data.items) ? data.items : [];
}
function withBusy(button, promise) {
  if (button) button.disabled = true;
  return promise.then(function (v) {
    if (button) button.disabled = false;
    return v;
  }, function (e) {
    if (button) button.disabled = false;
    throw e;
  });
}
function loadInto(container, loader, render, errorTitle) {
  clear(container);
  append(container, loadingEl());
  return loader().then(function (data) {
    clear(container);
    render(data);
  }).catch(function (err) {
    clear(container);
    append(container, notice("Could not load: " + err.message, true));
    toastError(err, errorTitle || "Load failed");
  });
}
function refreshAgents() {
  return api("/v1/agents?limit=200&offset=0").then(function (d) {
    state.agents = itemsOf(d);
    return state.agents;
  });
}
function refreshRewards() {
  return api("/v1/rewards?limit=200&offset=0").then(function (d) {
    state.rewards = itemsOf(d);
    return state.rewards;
  });
}

/* ---------------- Overview ---------------- */
function renderOverview(root) {
  clear(root);
  sectionHead(root, "Overview",
    "Recognition, feedback, and evaluation for your agents — three separate signals. " +
    "A reward is recognition only: it never grants privileges, certifies correctness, or changes model weights.");
  var stats = el("div", "grid");
  var usageCard = card("Plan & usage");
  var recentCard = card("Recent events");
  append(root, stats, usageCard, recentCard);
  append(stats, loadingEl("Loading analytics…"));
  append(usageCard, loadingEl());
  append(recentCard, loadingEl());

  api("/v1/analytics/performance").then(function (a) {
    clear(stats);
    a = a || {};
    [
      [a.agents_total, "Agents"],
      [a.events_total, "Events"],
      [a.recognition_total, "Recognition issued"],
      [a.evaluations_total, "Evaluations"],
      [a.average_evaluation_score === null || a.average_evaluation_score === undefined
        ? "—" : Number(a.average_evaluation_score).toFixed(1), "Avg. evaluation score (0–100)"]
    ].forEach(function (pair) {
      var s = el("div", "stat");
      append(s, el("div", "num", fmtNum(pair[0])), el("div", "lbl", pair[1]));
      stats.appendChild(s);
    });
  }).catch(function (err) {
    clear(stats);
    append(stats, notice("Analytics unavailable: " + err.message, true));
    toastError(err, "Analytics failed to load");
  });

  api("/v1/usage").then(function (u) {
    clear(usageCard);
    append(usageCard, el("h2", null, "Plan & usage"));
    usageCard.appendChild(usageMeters(u));
    var link = btn("View billing / usage", "btn-sm", function () { showSection("billing"); });
    append(usageCard, link);
  }).catch(function (err) {
    clear(usageCard);
    append(usageCard, el("h2", null, "Plan & usage"),
      notice("Usage unavailable: " + err.message, true));
  });

  api("/v1/events?limit=10&offset=0").then(function (d) {
    clear(recentCard);
    append(recentCard, el("h2", null, "Recent events"));
    var items = itemsOf(d);
    if (!items.length) {
      append(recentCard, emptyState("No events yet — events appear here as your agents report activity."));
      return;
    }
    recentCard.appendChild(eventsTable(items));
  }).catch(function (err) {
    clear(recentCard);
    append(recentCard, el("h2", null, "Recent events"),
      notice("Events unavailable: " + err.message, true));
  });
}
function usageMeters(u) {
  var wrap = el("div");
  u = u || {};
  var head = el("p");
  append(head, "Plan: ", badge(u.plan || "—", "badge-gold"),
    u.period ? el("span", "muted", "  ·  Period: " + u.period) : null);
  append(wrap, head);
  [["Events", u.events_used, u.events_quota],
   ["API requests", u.api_requests_used, u.api_requests_quota]].forEach(function (row) {
    var used = Number(row[1] || 0), quota = row[2];
    append(wrap, el("div", "small", row[0] + ": " + fmtNum(used) + " / " +
      (quota === null || quota === undefined ? "unlimited" : fmtNum(quota))));
    if (quota) {
      var meter = el("div", "meter" + (used > quota ? " over" : ""));
      var fill = el("div");
      fill.style.width = Math.min(100, Math.round(used / quota * 100)) + "%";
      meter.setAttribute("role", "progressbar");
      meter.setAttribute("aria-label", row[0] + " usage");
      meter.setAttribute("aria-valuenow", String(used));
      meter.setAttribute("aria-valuemax", String(quota));
      meter.appendChild(fill);
      wrap.appendChild(meter);
    }
  });
  return wrap;
}
function eventsTable(items) {
  return table(["When", "Type", "Agent", "Task", "Event ID"], items.map(function (e) {
    return [fmtDate(e.created_at), badge(e.event_type || "—"), agentName(e.agent_id),
      e.task_id || "—", el("span", "mono", shortId(e.id))];
  }));
}

/* ---------------- Agents ---------------- */
function renderAgents(root) {
  clear(root);
  sectionHead(root, "Agents",
    "Register the AI agents you want to recognize, give feedback to, and evaluate. " +
    "Status controls whether an agent is active, paused, or retired.");
  var listCard = card("Your agents");
  var listBox = el("div");
  append(listCard, listBox);

  var formCard = card("Register an agent");
  var form = el("form");
  var name = textInput({ required: "required", placeholder: "e.g. Support Copilot" });
  var model = textInput({ placeholder: "e.g. model-name" });
  var provider = textInput({ placeholder: "e.g. provider-name" });
  var desc = textArea({ placeholder: "What does this agent do?" });
  var row = el("div", "form-row");
  append(row, field("Model", model), field("Provider", provider));
  append(form, field("Name", name), row, field("Description", desc), submitBtn("Register agent"));
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var submit = form.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/agents", { method: "POST", body: {
      name: name.value.trim(), description: desc.value.trim(),
      model: model.value.trim(), provider: provider.value.trim()
    }})).then(function () {
      toast("Agent registered", name.value.trim(), "ok");
      form.reset();
      loadAgents();
    }).catch(function (err) { toastError(err, "Could not register agent"); });
  });
  append(formCard, form);

  var historyCard = card("Agent history");
  var historyBox = el("div");
  append(historyBox, emptyState("Select “History” on an agent to see its events, feedback, recognition, and evaluations."));
  append(historyCard, historyBox);

  append(root, listCard, formCard, historyCard);

  function loadAgents() {
    loadInto(listBox, refreshAgents, function (agents) {
      if (!agents.length) {
        append(listBox, emptyState("No agents yet — register your first agent below."));
        return;
      }
      listBox.appendChild(table(["Name", "Model / provider", "Status", "Created", "Actions"],
        agents.map(function (a) {
          var statusSel = selectInput([
            { value: "active", label: "active" },
            { value: "paused", label: "paused" },
            { value: "retired", label: "retired" }
          ], a.status || "active");
          statusSel.setAttribute("aria-label", "Status for " + (a.name || a.id));
          statusSel.style.width = "auto";
          statusSel.addEventListener("change", function () {
            statusSel.disabled = true;
            api("/v1/agents/" + encodeURIComponent(a.id), {
              method: "PATCH", body: { status: statusSel.value }
            }).then(function () {
              toast("Agent status updated", (a.name || a.id) + " → " + statusSel.value, "ok");
              loadAgents();
            }).catch(function (err) {
              statusSel.disabled = false;
              statusSel.value = a.status || "active";
              toastError(err, "Could not update status");
            });
          });
          var actions = el("div", "actions");
          append(actions, statusSel, btn("History", "btn-sm", function () { loadHistory(a); }));
          var nameCell = el("div");
          append(nameCell, el("strong", null, a.name || "—"),
            a.description ? el("div", "small muted", a.description) : null,
            el("div", "mono faint", shortId(a.id)));
          return [nameCell,
            [a.model, a.provider].filter(Boolean).join(" / ") || "—",
            statusBadge(a.status), fmtDate(a.created_at), actions];
        })));
    }, "Agents failed to load");
  }
  function loadHistory(agent) {
    clear(historyBox);
    append(historyBox, loadingEl("Loading history for " + (agent.name || agent.id) + "…"));
    api("/v1/agents/" + encodeURIComponent(agent.id) + "/history").then(function (h) {
      clear(historyBox);
      append(historyBox, el("h3", null, "History — " + (agent.name || agent.id)));
      h = h || {};
      // Tolerate either a flat items list or grouped collections.
      var groups = [
        ["Events", h.events], ["Feedback", h.feedback],
        ["Recognition", h.recognition], ["Evaluations", h.evaluations]
      ];
      var anyGroup = groups.some(function (g) { return Array.isArray(g[1]) || (g[1] && g[1].items); });
      if (!anyGroup) {
        var items = itemsOf(h);
        if (!items.length) {
          append(historyBox, emptyState("No history yet for this agent."));
          return;
        }
        historyBox.appendChild(table(["When", "Kind / type", "Detail"], items.map(function (it) {
          return [fmtDate(it.created_at), it.kind || it.event_type || it.type || "—",
            it.message || it.reason || it.name || shortId(it.id)];
        })));
        return;
      }
      groups.forEach(function (g) {
        var items = itemsOf(g[1]);
        append(historyBox, el("h4", null, g[0] + " (" + items.length + ")"));
        if (!items.length) { append(historyBox, el("p", "muted small", "None yet.")); return; }
        historyBox.appendChild(table(["When", "Type / kind", "Detail"], items.slice(0, 50).map(function (it) {
          var detail = it.message || it.reason || it.reward_name || it.name ||
            (it.weighted_score !== undefined ? "Score " + it.weighted_score : "") || shortId(it.id);
          return [fmtDate(it.created_at), it.event_type || it.kind || it.level || it.evaluator_type || "—", detail];
        })));
      });
    }).catch(function (err) {
      clear(historyBox);
      append(historyBox, notice("History unavailable: " + err.message, true));
      toastError(err, "History failed to load");
    });
  }
  loadAgents();
}

/* ---------------- Recognition ---------------- */
function renderRecognition(root) {
  clear(root);
  sectionHead(root, "Recognition",
    "Issue ASCII rewards as a recognition signal. Recognition is separate from feedback and " +
    "evaluation: it never grants privileges, certifies correctness, or changes model weights.");
  var libCard = card("Reward library");
  var libBox = el("div");
  append(libCard, libBox);

  var issueCard = card("Issue recognition");
  var issueBox = el("div");
  append(issueCard, issueBox);

  var histCard = card("Recognition history");
  var histBox = el("div");
  append(histCard, histBox);

  var customCard = card("Create a custom reward");
  var cForm = el("form");
  var cName = textInput({ required: "required", placeholder: "e.g. Golden Star" });
  var cCategory = textInput({ placeholder: "e.g. achievement" });
  var cTags = textInput({ placeholder: "comma, separated, tags" });
  var cArt = textArea({ required: "required", rows: "6", spellcheck: "false",
    placeholder: "Paste ASCII art here", style: "font-family:var(--mono)" });
  var cRow = el("div", "form-row");
  append(cRow, field("Category", cCategory), field("Tags", cTags, "Comma-separated."));
  append(cForm, field("Name", cName), cRow,
    field("ASCII art", cArt, "Rendered exactly as typed, in a monospace block."), submitBtn("Create reward"));
  cForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var tags = cTags.value.split(",").map(function (t) { return t.trim(); }).filter(Boolean);
    var submit = cForm.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/rewards", { method: "POST", body: {
      name: cName.value.trim(), art: cArt.value, tags: tags, category: cCategory.value.trim()
    }})).then(function () {
      toast("Custom reward created", cName.value.trim(), "ok");
      cForm.reset();
      loadLibrary();
    }).catch(function (err) { toastError(err, "Could not create reward"); });
  });
  append(customCard, cForm);

  append(root, libCard, issueCard, histCard, customCard);

  function loadLibrary() {
    loadInto(libBox, refreshRewards, function (rewards) {
      buildIssueForm();
      if (!rewards.length) {
        append(libBox, emptyState("No rewards in the library yet — create a custom reward below."));
        return;
      }
      var grid = el("div", "grid");
      rewards.forEach(function (r) {
        var c = el("div", "card reward-card");
        c.style.marginBottom = "0";
        var art = el("pre", "art");
        art.textContent = r.art || ""; // textContent: art is never interpreted as HTML
        append(c, el("h3", null, r.name || "—"), art);
        var meta = el("div", "tags");
        if (r.category) meta.appendChild(badge(r.category, "badge-gold"));
        if (r.source) meta.appendChild(badge(r.source));
        (r.tags || []).forEach(function (t) { meta.appendChild(badge(t)); });
        append(c, meta);
        append(c, btn("Use in issue form", "btn-sm", function () {
          var sel = document.getElementById("issue-reward");
          if (sel) {
            sel.value = r.id;
            sel.focus();
            toast("Reward selected", r.name || "", "ok");
          }
        }));
        grid.appendChild(c);
      });
      libBox.appendChild(grid);
    }, "Reward library failed to load");
  }
  function buildIssueForm() {
    clear(issueBox);
    if (!state.agents.length) {
      append(issueBox, emptyState("No agents yet — register your first agent on the Agents tab, then issue recognition here."));
      return;
    }
    if (!state.rewards.length) {
      append(issueBox, emptyState("No rewards available yet — create a custom reward below first."));
      return;
    }
    var form = el("form");
    var agentSel = selectInput(agentOptions(false));
    var rewardSel = selectInput(state.rewards.map(function (r) {
      return { value: r.id, label: r.name || String(r.id) };
    }));
    rewardSel.id = "issue-reward";
    var level = selectInput([
      { value: "+1", label: "+1" }, { value: "+10", label: "+10" },
      { value: "+100", label: "+100" }, { value: "LEGENDARY", label: "LEGENDARY" }
    ], "+1");
    var taskId = textInput({ placeholder: "Optional task identifier" });
    var message = textArea({ placeholder: "Message shown with the recognition" });
    var reason = textArea({ placeholder: "Why is this being issued? (recorded for audit)" });
    var row1 = el("div", "form-row");
    append(row1, field("Agent", agentSel), field("Reward", rewardSel));
    var row2 = el("div", "form-row");
    append(row2, field("Level", level), field("Task ID (optional)", taskId));
    append(form, row1, row2, field("Message", message), field("Reason", reason),
      submitBtn("Issue recognition"));
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var submit = form.querySelector("button[type=submit]");
      withBusy(submit, api("/v1/recognition", { method: "POST", body: {
        agent_id: agentSel.value, reward_id: rewardSel.value, level: level.value,
        message: message.value.trim(), reason: reason.value.trim(),
        task_id: taskId.value.trim() || null
      }})).then(function () {
        toast("Recognition issued", "Recorded as a recognition signal only.", "ok");
        message.value = ""; reason.value = ""; taskId.value = "";
        loadHistory();
      }).catch(function (err) { toastError(err, "Could not issue recognition"); });
    });
    issueBox.appendChild(form);
  }
  function loadHistory() {
    loadInto(histBox, function () {
      return api("/v1/recognition?limit=100&offset=0");
    }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(histBox, emptyState("No recognition issued yet."));
        return;
      }
      histBox.appendChild(table(["When", "Agent", "Reward", "Level", "Message / reason", "Status", "Actions"],
        items.map(function (r) {
          var reward = state.rewards.filter(function (x) {
            return String(x.id) === String(r.reward_id);
          })[0];
          var revoked = r.status === "revoked" || !!r.revoked_at;
          var actions = el("div", "actions");
          if (!revoked) {
            actions.appendChild(btn("Revoke", "btn-sm btn-danger", function () {
              var reason = window.prompt("Reason for revoking this recognition:");
              if (reason === null) return;
              api("/v1/recognition/" + encodeURIComponent(r.id) + "/revoke", {
                method: "POST", body: { reason: reason }
              }).then(function () {
                toast("Recognition revoked", "", "ok");
                loadHistory();
              }).catch(function (err) { toastError(err, "Could not revoke recognition"); });
            }));
          }
          return [fmtDate(r.created_at), agentName(r.agent_id),
            r.reward_name || (reward && reward.name) || shortId(r.reward_id),
            badge(r.level || "—", "badge-gold"),
            [r.message, r.reason].filter(Boolean).join(" — ") || "—",
            revoked ? badge("revoked", "badge-red") : badge("issued", "badge-ok"),
            actions];
        })));
    }, "Recognition history failed to load");
  }
  refreshAgents().catch(function () { /* surfaced by library/history loads */ })
    .then(function () { loadLibrary(); loadHistory(); });
}

/* ---------------- Feedback ---------------- */
function renderFeedback(root) {
  clear(root);
  sectionHead(root, "Feedback",
    "Labeled feedback for an agent's work — positive, negative, approval, rejection, corrective, " +
    "or automated. Feedback is separate from recognition and from scored evaluation.");
  var formCard = card("Submit feedback");
  var formBox = el("div");
  append(formCard, formBox);
  var listCard = card("Feedback history");
  var listBox = el("div");
  append(listCard, listBox);
  append(root, formCard, listCard);

  function buildForm() {
    clear(formBox);
    if (!state.agents.length) {
      append(formBox, emptyState("No agents yet — register your first agent on the Agents tab, then submit feedback here."));
      return;
    }
    var form = el("form");
    var agentSel = selectInput(agentOptions(false));
    var kind = selectInput(["positive", "negative", "approval", "rejection", "corrective", "automated"]
      .map(function (k) { return { value: k, label: k }; }));
    var category = textInput({ placeholder: "e.g. accuracy, tone, safety" });
    var taskId = textInput({ placeholder: "Optional task identifier" });
    var score = textInput({ type: "number", step: "any", placeholder: "Optional" });
    var message = textArea({ placeholder: "What happened, and what should change or continue?" });
    var row1 = el("div", "form-row");
    append(row1, field("Agent", agentSel), field("Kind", kind));
    var row2 = el("div", "form-row");
    append(row2, field("Category", category), field("Task ID (optional)", taskId));
    append(form, row1, row2, field("Score (optional)", score), field("Message", message),
      submitBtn("Submit feedback"));
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var body = {
        agent_id: agentSel.value, task_id: taskId.value.trim() || null,
        kind: kind.value, category: category.value.trim(), message: message.value.trim()
      };
      if (score.value !== "") body.score = Number(score.value);
      var submit = form.querySelector("button[type=submit]");
      withBusy(submit, api("/v1/feedback", { method: "POST", body: body }))
        .then(function () {
          toast("Feedback recorded", kind.value, "ok");
          message.value = ""; score.value = "";
          loadList();
        }).catch(function (err) { toastError(err, "Could not submit feedback"); });
    });
    formBox.appendChild(form);
  }
  function loadList() {
    loadInto(listBox, function () { return api("/v1/feedback?limit=100&offset=0"); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(listBox, emptyState("No feedback yet — submit the first feedback above."));
        return;
      }
      listBox.appendChild(table(["When", "Agent", "Kind", "Category", "Score", "Message"],
        items.map(function (f) {
          var kindCls = (f.kind === "positive" || f.kind === "approval") ? "badge-ok"
            : (f.kind === "negative" || f.kind === "rejection") ? "badge-red" : "badge-warn";
          return [fmtDate(f.created_at), agentName(f.agent_id), badge(f.kind || "—", kindCls),
            f.category || "—", f.score === null || f.score === undefined ? "—" : fmtNum(f.score),
            f.message || "—"];
        })));
    }, "Feedback failed to load");
  }
  refreshAgents().catch(function () {}).then(function () { buildForm(); loadList(); });
}

/* ---------------- Evaluations ---------------- */
function renderEvaluations(root) {
  clear(root);
  sectionHead(root, "Evaluations",
    "Scored evaluations against criteria you define. The weighted score (0–100) is computed by the " +
    "server. An evaluation records an assessment — it does not certify correctness.");
  var formCard = card("Submit an evaluation");
  var formBox = el("div");
  append(formCard, formBox);
  var listCard = card("Evaluation history");
  var listBox = el("div");
  append(listCard, listBox);
  append(root, formCard, listCard);

  function criteriaRow(name, score, max, weight) {
    var row = el("div", "criteria-row");
    var n = textInput({ required: "required", placeholder: "Criterion name", value: name || "" });
    var s = textInput({ type: "number", step: "any", min: "0", required: "required", value: score === undefined ? "" : String(score) });
    var m = textInput({ type: "number", step: "any", min: "0", required: "required", value: max === undefined ? "10" : String(max) });
    var w = textInput({ type: "number", step: "any", min: "0", required: "required", value: weight === undefined ? "1" : String(weight) });
    n.dataset.role = "c-name"; s.dataset.role = "c-score";
    m.dataset.role = "c-max"; w.dataset.role = "c-weight";
    var remove = btn("Remove", "btn-sm btn-danger", function () {
      if (row.parentNode) row.parentNode.removeChild(row);
    });
    append(row, field("Criterion", n), field("Score", s), field("Max score", m),
      field("Weight", w), remove);
    return row;
  }
  function buildForm() {
    clear(formBox);
    if (!state.agents.length) {
      append(formBox, emptyState("No agents yet — register your first agent on the Agents tab, then evaluate it here."));
      return;
    }
    var form = el("form");
    var agentSel = selectInput(agentOptions(false));
    var evaluator = selectInput([
      { value: "human", label: "human" }, { value: "automated", label: "automated" }
    ]);
    var taskId = textInput({ placeholder: "Optional task identifier" });
    var notes = textArea({ placeholder: "Evaluator notes" });
    var criteriaBox = el("div");
    append(criteriaBox, el("h3", null, "Criteria"),
      criteriaRow("Accuracy", "", 10, 1), criteriaRow("Helpfulness", "", 10, 1));
    var addBtn = btn("Add criterion", "btn-sm", function () {
      criteriaBox.appendChild(criteriaRow("", "", 10, 1));
    });
    var row1 = el("div", "form-row");
    append(row1, field("Agent", agentSel),
      field("Evaluator type", evaluator, "Labeled on the record: human or automated."));
    append(form, row1, field("Task ID (optional)", taskId), criteriaBox,
      el("div", "actions", null), field("Notes", notes), submitBtn("Submit evaluation"));
    form.querySelector(".actions").appendChild(addBtn);
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var criteria = [];
      var rows = criteriaBox.querySelectorAll(".criteria-row");
      for (var i = 0; i < rows.length; i++) {
        criteria.push({
          name: rows[i].querySelector("[data-role=c-name]").value.trim(),
          score: Number(rows[i].querySelector("[data-role=c-score]").value),
          max_score: Number(rows[i].querySelector("[data-role=c-max]").value),
          weight: Number(rows[i].querySelector("[data-role=c-weight]").value)
        });
      }
      if (!criteria.length) {
        toast("Add at least one criterion", "", "error");
        return;
      }
      var submit = form.querySelector("button[type=submit]");
      withBusy(submit, api("/v1/evaluations", { method: "POST", body: {
        agent_id: agentSel.value, task_id: taskId.value.trim() || null,
        evaluator_type: evaluator.value, criteria: criteria, notes: notes.value.trim()
      }})).then(function (created) {
        var ws = created && created.weighted_score;
        toast("Evaluation recorded",
          ws === undefined || ws === null ? "" : "Weighted score: " + Number(ws).toFixed(1) + " / 100", "ok");
        notes.value = "";
        loadList();
      }).catch(function (err) { toastError(err, "Could not submit evaluation"); });
    });
    formBox.appendChild(form);
  }
  function loadList() {
    loadInto(listBox, function () { return api("/v1/evaluations?limit=100&offset=0"); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(listBox, emptyState("No evaluations yet — submit the first evaluation above."));
        return;
      }
      listBox.appendChild(table(["When", "Agent", "Evaluator", "Weighted score", "Criteria", "Notes"],
        items.map(function (e) {
          var crit = (e.criteria || []).map(function (c) {
            return c.name + ": " + c.score + "/" + c.max_score + " (w " + c.weight + ")";
          }).join("; ");
          return [fmtDate(e.created_at), agentName(e.agent_id),
            badge(e.evaluator_type || "—", e.evaluator_type === "human" ? "badge-gold" : ""),
            e.weighted_score === null || e.weighted_score === undefined
              ? "—" : Number(e.weighted_score).toFixed(1) + " / 100",
            crit || "—", e.notes || "—"];
        })));
    }, "Evaluations failed to load");
  }
  refreshAgents().catch(function () {}).then(function () { buildForm(); loadList(); });
}

/* ---------------- Analytics ---------------- */
function barList(obj, emptyText) {
  var keys = obj ? Object.keys(obj) : [];
  if (!keys.length) return emptyState(emptyText);
  keys.sort(function (a, b) { return Number(obj[b]) - Number(obj[a]); });
  var max = Math.max.apply(null, keys.map(function (k) { return Number(obj[k]) || 0; }).concat([1]));
  var wrap = el("div");
  keys.forEach(function (k) {
    var row = el("div", "bar-row");
    var track = el("div", "bar-track");
    var fill = el("div", "bar-fill");
    fill.style.width = Math.round((Number(obj[k]) || 0) / max * 100) + "%";
    track.appendChild(fill);
    append(row, el("div", "small", k), track, el("div", "small", fmtNum(obj[k])));
    wrap.appendChild(row);
  });
  return wrap;
}
function renderAnalytics(root) {
  clear(root);
  sectionHead(root, "Analytics",
    "Counts computed by the server from your organization's real records. " +
    "Nothing here is estimated or simulated.");
  var box = el("div");
  append(root, box);
  loadInto(box, function () { return api("/v1/analytics/performance"); }, function (a) {
    a = a || {};
    var stats = el("div", "grid");
    [[a.agents_total, "Agents"], [a.events_total, "Events"],
     [a.recognition_total, "Recognition issued"], [a.evaluations_total, "Evaluations"],
     [a.average_evaluation_score === null || a.average_evaluation_score === undefined
       ? "—" : Number(a.average_evaluation_score).toFixed(1), "Avg. evaluation score (0–100)"]
    ].forEach(function (pair) {
      var s = el("div", "stat");
      append(s, el("div", "num", fmtNum(pair[0])), el("div", "lbl", pair[1]));
      stats.appendChild(s);
    });
    append(box, stats);

    var cols = el("div", "two-col");
    var c1 = card("Events by type");
    c1.appendChild(barList(a.events_by_type, "No events recorded yet."));
    var c2 = card("Feedback by kind");
    c2.appendChild(barList(a.feedback_by_kind, "No feedback recorded yet."));
    var c3 = card("Recognition by reward");
    c3.appendChild(barList(a.recognition_by_reward, "No recognition issued yet."));
    var c4 = card("Daily events");
    var daily = Array.isArray(a.daily_events) ? a.daily_events : [];
    if (!daily.length) {
      c4.appendChild(emptyState("No daily event data yet."));
    } else {
      var dailyObj = {};
      daily.forEach(function (d) { dailyObj[d.date] = d.count; });
      c4.appendChild(barList(dailyObj, "No daily event data yet."));
      c4.appendChild(table(["Date", "Events"], daily.map(function (d) {
        return [d.date, fmtNum(d.count)];
      })));
    }
    append(cols, c1, c2, c3, c4);
    append(box, cols);
  }, "Analytics failed to load");
}

/* ---------------- Events ---------------- */
function renderEvents(root) {
  clear(root);
  sectionHead(root, "Events",
    "Raw activity events reported for your agents. Filter by event type or agent.");
  var toolbar = el("div", "toolbar");
  var typeInput = textInput({ placeholder: "e.g. task_completed" });
  var agentSel = selectInput([{ value: "", label: "All agents" }]);
  var applyBtn = btn("Apply filters", "btn-primary", loadList);
  var clearBtn = btn("Clear", "", function () {
    typeInput.value = ""; agentSel.value = ""; loadList();
  });
  append(toolbar, field("Event type", typeInput), field("Agent", agentSel), applyBtn, clearBtn);

  var emitCard = card("Record an event");
  var emitBox = el("div");
  append(emitCard, emitBox);

  var listCard = card("Events");
  var listBox = el("div");
  append(listCard, listBox);
  append(root, toolbar, listCard, emitCard);

  function loadList() {
    var qs = "?limit=100&offset=0";
    if (typeInput.value.trim()) qs += "&event_type=" + encodeURIComponent(typeInput.value.trim());
    if (agentSel.value) qs += "&agent_id=" + encodeURIComponent(agentSel.value);
    loadInto(listBox, function () { return api("/v1/events" + qs); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(listBox, emptyState("No events match — record an event below or clear the filters."));
        return;
      }
      listBox.appendChild(table(["When", "Type", "Agent", "Task", "Metadata", "Event ID"],
        items.map(function (e) {
          var meta = e.metadata && Object.keys(e.metadata).length
            ? JSON.stringify(e.metadata) : "—";
          return [fmtDate(e.created_at), badge(e.event_type || "—"), agentName(e.agent_id),
            e.task_id || "—", el("span", "mono small", meta), el("span", "mono", shortId(e.id))];
        })));
      if (d && typeof d.total === "number") {
        append(listBox, el("p", "hint", "Showing " + items.length + " of " + d.total + " events."));
      }
    }, "Events failed to load");
  }
  function buildEmitForm() {
    clear(emitBox);
    if (!state.agents.length) {
      append(emitBox, emptyState("No agents yet — register your first agent on the Agents tab, then record events here."));
      return;
    }
    var form = el("form");
    var agent = selectInput(agentOptions(false));
    var type = textInput({ required: "required", placeholder: "e.g. task_completed" });
    var taskId = textInput({ placeholder: "Optional task identifier" });
    var metadata = textArea({ placeholder: '{"key": "value"}', spellcheck: "false" });
    var row = el("div", "form-row");
    append(row, field("Agent", agent), field("Event type", type));
    append(form, row, field("Task ID (optional)", taskId),
      field("Metadata (JSON, optional)", metadata), submitBtn("Record event"));
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var meta = {};
      if (metadata.value.trim()) {
        try { meta = JSON.parse(metadata.value); }
        catch (e) { toast("Metadata must be valid JSON", e.message, "error"); return; }
      }
      var submit = form.querySelector("button[type=submit]");
      withBusy(submit, api("/v1/events", { method: "POST", body: {
        event_type: type.value.trim(), agent_id: agent.value,
        task_id: taskId.value.trim() || null, metadata: meta
      }})).then(function () {
        toast("Event recorded", type.value.trim(), "ok");
        loadList();
      }).catch(function (err) { toastError(err, "Could not record event"); });
    });
    emitBox.appendChild(form);
  }
  refreshAgents().catch(function () {}).then(function () {
    var current = agentSel.value;
    clear(agentSel);
    agentOptions(true).forEach(function (o) {
      var opt = el("option", null, o.label);
      opt.value = o.value;
      agentSel.appendChild(opt);
    });
    agentSel.value = current;
    buildEmitForm();
    loadList();
  });
}

/* ---------------- API Keys ---------------- */
function keyReveal(created) {
  var box = el("div", "key-reveal");
  append(box, el("strong", null, "Copy this key now — it is shown only once."));
  append(box, el("p", "small muted",
    "Store it somewhere safe. Anyone with this key can act with its role in this organization. " +
    "If you lose it, rotate or delete the key and create a new one."));
  var keyText = el("p", "mono", created.key || "");
  append(box, keyText);
  var actions = el("div", "actions");
  actions.appendChild(btn("Copy key", "btn-sm btn-primary", function () {
    function done() { toast("Key copied", "Paste it into your secret store now.", "ok"); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(created.key || "").then(done, function () {
        toast("Copy failed", "Select the key text and copy it manually.", "error");
      });
    } else {
      toast("Copy unavailable", "Select the key text and copy it manually.", "error");
    }
  }));
  actions.appendChild(btn("Dismiss", "btn-sm", function () {
    if (box.parentNode) box.parentNode.removeChild(box);
  }));
  append(box, actions);
  return box;
}
function renderApiKeys(root) {
  clear(root);
  sectionHead(root, "API Keys",
    "Keys authenticate API and SDK calls for the active organization. " +
    "A key is displayed in full only once, at creation or rotation.");
  var revealBox = el("div");
  var createCard = card("Create an API key");
  var form = el("form");
  var name = textInput({ required: "required", placeholder: "e.g. production backend" });
  var role = selectInput([
    { value: "admin", label: "admin" }, { value: "member", label: "member" },
    { value: "viewer", label: "viewer" }
  ], "member");
  var row = el("div", "form-row");
  append(row, field("Name", name), field("Role", role));
  append(form, row, submitBtn("Create key"));
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var submit = form.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/api-keys", { method: "POST", body: {
      name: name.value.trim(), role: role.value
    }})).then(function (created) {
      clear(revealBox);
      revealBox.appendChild(keyReveal(created || {}));
      toast("API key created", "Copy it now — it will not be shown again.", "ok");
      form.reset();
      loadList();
    }).catch(function (err) { toastError(err, "Could not create API key"); });
  });
  append(createCard, form);

  var listCard = card("Your API keys");
  var listBox = el("div");
  append(listCard, listBox);
  append(root, revealBox, createCard, listCard);

  function loadList() {
    loadInto(listBox, function () { return api("/v1/api-keys?limit=100&offset=0"); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(listBox, emptyState("No API keys yet — create your first key above."));
        return;
      }
      listBox.appendChild(table(["Name", "Prefix", "Role", "Created", "Last used", "Actions"],
        items.map(function (k) {
          var actions = el("div", "actions");
          actions.appendChild(btn("Rotate", "btn-sm", function () {
            if (!window.confirm("Rotate this key? The old key stops working immediately.")) return;
            api("/v1/api-keys/" + encodeURIComponent(k.id) + "/rotate", { method: "POST", body: {} })
              .then(function (created) {
                clear(revealBox);
                revealBox.appendChild(keyReveal(created || {}));
                toast("Key rotated", "Copy the new key now — it will not be shown again.", "ok");
                loadList();
              }).catch(function (err) { toastError(err, "Could not rotate key"); });
          }));
          actions.appendChild(btn("Delete", "btn-sm btn-danger", function () {
            if (!window.confirm("Delete this API key? Calls using it will start failing.")) return;
            api("/v1/api-keys/" + encodeURIComponent(k.id), { method: "DELETE" })
              .then(function () {
                toast("API key deleted", k.name || "", "ok");
                loadList();
              }).catch(function (err) { toastError(err, "Could not delete key"); });
          }));
          return [k.name || "—", el("span", "mono", k.prefix || "—"), badge(k.role || "—"),
            fmtDate(k.created_at), fmtDate(k.last_used_at), actions];
        })));
    }, "API keys failed to load");
  }
  loadList();
}

/* ---------------- Organizations / Team ---------------- */
function renderOrganizations(root) {
  clear(root);
  sectionHead(root, "Organizations / Team",
    "Switch organizations from the header. Invite teammates by email — they must already " +
    "have a TreatYourAI account — and manage their roles here.");
  var orgsCard = card("Your organizations");
  var orgsBox = el("div");
  append(orgsCard, orgsBox);

  var createCard = card("Create an organization");
  var cForm = el("form");
  var cName = textInput({ required: "required", placeholder: "Organization name" });
  append(cForm, field("Name", cName), submitBtn("Create organization"));
  cForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var submit = cForm.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/organizations", { method: "POST", body: { name: cName.value.trim() } }))
      .then(function (created) {
        toast("Organization created", cName.value.trim(), "ok");
        cForm.reset();
        return refreshMe().then(function () {
          if (created && created.id) setOrgId(created.id);
          syncOrgSwitcher();
          renderOrganizations(root);
        });
      }).catch(function (err) { toastError(err, "Could not create organization"); });
  });
  append(createCard, cForm);

  var membersCard = card("Team members");
  var membersBox = el("div");
  append(membersCard, membersBox);

  var inviteCard = card("Invite a member");
  var iForm = el("form");
  var iEmail = textInput({ type: "email", required: "required", placeholder: "teammate@example.com" });
  var iRole = selectInput([
    { value: "admin", label: "admin" }, { value: "member", label: "member" },
    { value: "viewer", label: "viewer" }
  ], "member");
  var iRow = el("div", "form-row");
  append(iRow, field("Email", iEmail,
    "The person must already have a TreatYourAI account with this email."),
    field("Role", iRole));
  append(iForm, iRow, submitBtn("Add member"));
  iForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var org = currentOrg();
    if (!org) { toast("No active organization", "", "error"); return; }
    var submit = iForm.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/organizations/" + encodeURIComponent(org.id) + "/members", {
      method: "POST", body: { email: iEmail.value.trim(), role: iRole.value }
    })).then(function () {
      toast("Member added", iEmail.value.trim(), "ok");
      iForm.reset();
      loadMembers();
    }).catch(function (err) { toastError(err, "Could not add member"); });
  });
  append(inviteCard, iForm);

  append(root, orgsCard, membersCard, inviteCard, createCard);

  function loadOrgs() {
    loadInto(orgsBox, function () { return api("/v1/organizations?limit=100&offset=0"); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(orgsBox, emptyState("No organizations yet — create one below."));
        return;
      }
      orgsBox.appendChild(table(["Name", "Role", "Plan", "Active", "Actions"], items.map(function (o) {
        var known = state.organizations.filter(function (x) {
          return String(x.id) === String(o.id);
        })[0] || {};
        var isActive = String(o.id) === String(state.orgId);
        var actions = el("div", "actions");
        if (!isActive) {
          actions.appendChild(btn("Switch to this organization", "btn-sm", function () {
            setOrgId(o.id);
            syncOrgSwitcher();
            toast("Organization switched", o.name || "", "ok");
            renderOrganizations(root);
          }));
        }
        return [o.name || "—", badge(o.role || known.role || "—"),
          badge(o.plan || known.plan || "—", "badge-gold"),
          isActive ? badge("active", "badge-ok") : "—", actions];
      })));
    }, "Organizations failed to load");
  }
  function loadMembers() {
    var org = currentOrg();
    if (!org) {
      clear(membersBox);
      append(membersBox, emptyState("No active organization selected."));
      return;
    }
    loadInto(membersBox, function () {
      return api("/v1/organizations/" + encodeURIComponent(org.id) + "/members?limit=100&offset=0");
    }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(membersBox, emptyState("No members listed yet — invite a teammate below."));
        return;
      }
      membersBox.appendChild(table(["Member", "Email", "Role", "Actions"], items.map(function (m) {
        var userId = m.user_id || m.id;
        var roleSel = selectInput([
          { value: "admin", label: "admin" }, { value: "member", label: "member" },
          { value: "viewer", label: "viewer" }
        ], m.role || "member");
        roleSel.style.width = "auto";
        roleSel.setAttribute("aria-label", "Role for " + (m.email || userId));
        roleSel.addEventListener("change", function () {
          roleSel.disabled = true;
          api("/v1/organizations/" + encodeURIComponent(org.id) + "/members/" +
              encodeURIComponent(userId), { method: "PATCH", body: { role: roleSel.value } })
            .then(function () {
              toast("Role updated", (m.email || userId) + " → " + roleSel.value, "ok");
              loadMembers();
            }).catch(function (err) {
              roleSel.disabled = false;
              roleSel.value = m.role || "member";
              toastError(err, "Could not update role");
            });
        });
        var actions = el("div", "actions");
        append(actions, roleSel, btn("Remove", "btn-sm btn-danger", function () {
          if (!window.confirm("Remove " + (m.email || userId) + " from this organization?")) return;
          api("/v1/organizations/" + encodeURIComponent(org.id) + "/members/" +
              encodeURIComponent(userId), { method: "DELETE" })
            .then(function () {
              toast("Member removed", m.email || "", "ok");
              loadMembers();
            }).catch(function (err) { toastError(err, "Could not remove member"); });
        }));
        return [m.display_name || m.name || "—", m.email || "—", badge(m.role || "—"), actions];
      })));
    }, "Members failed to load");
  }
  loadOrgs();
  loadMembers();
}

/* ---------------- Audit ---------------- */
function renderAudit(root) {
  clear(root);
  sectionHead(root, "Audit",
    "Append-only audit trail for this organization. Verify recomputes the hash chain " +
    "on the server and reports whether it is intact.");
  var verifyCard = card("Chain verification");
  var verifyBox = el("div");
  append(verifyBox, el("p", "muted small", "Not verified yet in this session."));
  var verifyBtn = btn("Verify audit chain", "btn-primary", function () {
    clear(verifyBox);
    append(verifyBox, loadingEl("Verifying…"));
    withBusy(verifyBtn, api("/v1/audit/verify")).then(function (r) {
      clear(verifyBox);
      r = r || {};
      var line = el("p");
      append(line, r.valid ? badge("VALID", "badge-ok") : badge("INVALID", "badge-red"),
        el("span", null, "  " + fmtNum(r.entries) + " entries checked."));
      append(verifyBox, line);
      if (!r.valid) {
        append(verifyBox, notice(
          "The audit chain did not verify. Treat the trail as suspect and investigate before relying on it.", true));
      }
      toast(r.valid ? "Audit chain valid" : "Audit chain INVALID",
        fmtNum(r.entries) + " entries checked", r.valid ? "ok" : "error");
    }).catch(function (err) {
      clear(verifyBox);
      append(verifyBox, notice("Verification failed: " + err.message, true));
      toastError(err, "Audit verification failed");
    });
  });
  append(verifyCard, verifyBox, verifyBtn);

  var listCard = card("Audit entries");
  var listBox = el("div");
  append(listCard, listBox);
  append(root, verifyCard, listCard);

  loadInto(listBox, function () { return api("/v1/audit?limit=100&offset=0"); }, function (d) {
    var items = itemsOf(d);
    if (!items.length) {
      append(listBox, emptyState("No audit entries yet."));
      return;
    }
    listBox.appendChild(table(["When", "Actor", "Action", "Resource", "Hash"], items.map(function (e) {
      return [fmtDate(e.created_at),
        e.actor_email || e.actor_id || e.actor || "—",
        badge(e.action || e.event_type || "—"),
        [e.resource_type, e.resource_id ? shortId(e.resource_id) : null].filter(Boolean).join(" ") || "—",
        el("span", "mono small", e.hash ? String(e.hash).slice(0, 16) + "…" : "—")];
    })));
    if (d && typeof d.total === "number") {
      append(listBox, el("p", "hint", "Showing " + items.length + " of " + d.total + " entries."));
    }
  }, "Audit log failed to load");
}

/* ---------------- Billing / Usage ---------------- */
function renderBilling(root) {
  clear(root);
  sectionHead(root, "Billing / Usage",
    "Your current plan and metered usage for the active organization.");
  append(root, notice(
    "Billing is not enabled in this technical beta. No payment method is collected and " +
    "nothing is charged. Plan prices below are configurable pricing hypotheses for " +
    "evaluation — not an offer, quote, or checkout."));
  var usageCard = card("Current plan & usage");
  var usageBox = el("div");
  append(usageCard, usageBox);
  var plansCard = card("Plans (pricing hypotheses)");
  var plansBox = el("div");
  append(plansCard, plansBox);
  append(root, usageCard, plansCard);

  var currentPlan = null;
  loadInto(usageBox, function () { return api("/v1/usage"); }, function (u) {
    currentPlan = u && u.plan;
    usageBox.appendChild(usageMeters(u));
    loadPlans();
  }, "Usage failed to load");

  function planPrice(p) {
    if (p.price_usd_month !== undefined) {
      if (p.price_usd_month === null) return "Custom";
      if (p.price_usd_month === 0) return "Free";
      return "$" + p.price_usd_month + " / month";
    }
    if (p.price_display) return p.price_display;
    var cents = p.price_cents !== undefined ? p.price_cents
      : p.monthly_price_cents !== undefined ? p.monthly_price_cents : null;
    if (cents !== null && cents !== undefined) {
      return "$" + (Number(cents) / 100).toFixed(2) + (p.interval ? " / " + p.interval : " / month");
    }
    if (p.price !== undefined && p.price !== null) return "$" + p.price;
    return "—";
  }
  function loadPlans() {
    loadInto(plansBox, function () { return api("/v1/plans"); }, function (d) {
      var items = itemsOf(d);
      if (!items.length) {
        append(plansBox, emptyState("No plans are configured on this server yet."));
        return;
      }
      var grid = el("div", "grid");
      items.forEach(function (p) {
        var c = el("div", "card");
        c.style.marginBottom = "0";
        var title = el("h3", null, p.name || p.id || "Plan");
        append(c, title);
        if (currentPlan && (String(p.id) === String(currentPlan) ||
            String(p.name) === String(currentPlan))) {
          append(c, badge("current plan", "badge-gold"));
        }
        append(c, el("p", null, planPrice(p)));
        if (p.description) append(c, el("p", "muted small", p.description));
        var limits = [];
        if (p.events_quota !== undefined) limits.push("Events: " + fmtNum(p.events_quota));
        if (p.api_requests_quota !== undefined) limits.push("API requests: " + fmtNum(p.api_requests_quota));
        if (p.agents_limit !== undefined) limits.push("Agents: " + fmtNum(p.agents_limit));
        if (p.members_limit !== undefined) limits.push("Members: " + fmtNum(p.members_limit));
        (p.features || []).forEach(function (f) { limits.push(String(f)); });
        if (limits.length) {
          var ul = el("ul", "small muted");
          limits.forEach(function (l) { append(ul, el("li", null, l)); });
          c.appendChild(ul);
        }
        append(c, el("p", "hint", "Billing not enabled in beta — no checkout."));
        grid.appendChild(c);
      });
      plansBox.appendChild(grid);
    }, "Plans failed to load");
  }
}

/* ---------------- Developer ---------------- */
function renderDeveloper(root) {
  clear(root);
  sectionHead(root, "Developer",
    "Programmatic access to the same API this dashboard uses. Authenticate with a Bearer " +
    "token (session) or an API key, and scope requests with the X-Organization-Id header.");
  var apiCard = card("API reference");
  var healthBox = el("div");
  append(healthBox, loadingEl("Checking API health…"));
  var links = el("div", "actions");
  var openApi = el("a", "btn btn-sm", "OpenAPI document (/v1/openapi.json)");
  openApi.href = "/v1/openapi.json";
  openApi.target = "_blank";
  openApi.rel = "noopener";
  var healthLink = el("a", "btn btn-sm", "Health endpoint (/health)");
  healthLink.href = "/health";
  healthLink.target = "_blank";
  healthLink.rel = "noopener";
  append(links, openApi, healthLink,
    btn("Go to API Keys", "btn-sm", function () { showSection("apikeys"); }));
  append(apiCard, healthBox, links);
  api("/health").then(function (h) {
    clear(healthBox);
    var line = el("p");
    append(line, badge("API " + ((h && h.status) || "unknown"),
      h && h.status === "ok" ? "badge-ok" : "badge-warn"),
      el("span", "muted small", h && h.version ? "  version " + h.version : ""));
    append(healthBox, line);
  }).catch(function (err) {
    clear(healthBox);
    append(healthBox, notice("Health check failed: " + err.message, true));
  });

  var sdkCard = card("SDKs");
  append(sdkCard, el("p", "muted",
    "Official SDKs for Python, TypeScript, and Java wrap this API. They are distributed " +
    "with the platform package; point them at this origin and supply an API key from the " +
    "API Keys tab. Until an SDK is installed, the REST API below is the supported surface."));
  sdkCard.appendChild(table(["Language", "What it wraps", "Auth"], [
    ["Python", "Agents, events, feedback, evaluations, recognition, analytics", "API key (Bearer)"],
    ["TypeScript", "Agents, events, feedback, evaluations, recognition, analytics", "API key (Bearer)"],
    ["Java", "Agents, events, feedback, evaluations, recognition, analytics", "API key (Bearer)"]
  ]));

  var curlCard = card("Example requests");
  var org = currentOrg();
  var orgId = org ? org.id : "YOUR_ORG_ID";
  var example = [
    "# 1. Create an API key in the API Keys tab, then:",
    "export TREATYOURAI_API_KEY=\"<paste key>\"",
    "export TREATYOURAI_ORG_ID=\"" + orgId + "\"",
    "",
    "# 2. Register an agent",
    "curl -X POST /v1/agents \\",
    "  -H \"Authorization: Bearer $TREATYOURAI_API_KEY\" \\",
    "  -H \"X-Organization-Id: $TREATYOURAI_ORG_ID\" \\",
    "  -H \"Content-Type: application/json\" \\",
    "  -d '{\"name\":\"Support Copilot\",\"model\":\"model-name\",\"provider\":\"provider-name\"}'",
    "",
    "# 3. Record feedback (separate from recognition and evaluation)",
    "curl -X POST /v1/feedback \\",
    "  -H \"Authorization: Bearer $TREATYOURAI_API_KEY\" \\",
    "  -H \"X-Organization-Id: $TREATYOURAI_ORG_ID\" \\",
    "  -H \"Content-Type: application/json\" \\",
    "  -d '{\"agent_id\":\"<agent id>\",\"kind\":\"positive\",\"category\":\"accuracy\",\"message\":\"Correct, cited answer.\"}'",
    "",
    "# 4. Issue recognition (a signal only — no privileges, no weight changes)",
    "curl -X POST /v1/recognition \\",
    "  -H \"Authorization: Bearer $TREATYOURAI_API_KEY\" \\",
    "  -H \"X-Organization-Id: $TREATYOURAI_ORG_ID\" \\",
    "  -H \"Content-Type: application/json\" \\",
    "  -d '{\"agent_id\":\"<agent id>\",\"reward_id\":\"<reward id>\",\"level\":\"gold\",\"message\":\"Great work.\",\"reason\":\"Resolved the task correctly.\"}'"
  ].join("\n");
  var pre = el("pre", "code");
  pre.textContent = example;
  append(curlCard, pre,
    btn("Copy example", "btn-sm", function () {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(example).then(function () {
          toast("Example copied", "", "ok");
        }, function () { toast("Copy failed", "Select the text and copy it manually.", "error"); });
      } else {
        toast("Copy unavailable", "Select the text and copy it manually.", "error");
      }
    }));

  var errorsCard = card("Errors & conventions");
  append(errorsCard, el("p", "muted",
    "Errors return {\"error\": {\"code\", \"message\"}, \"correlation_id\"}. " +
    "Lists return {\"items\", \"total\", \"limit\", \"offset\"}. Include the correlation_id " +
    "when reporting a problem."));
  append(root, apiCard, sdkCard, curlCard, errorsCard);
}

/* ---------------- Settings ---------------- */
function renderSettings(root) {
  clear(root);
  sectionHead(root, "Settings", "Your profile and session.");
  var profileCard = card("Profile");
  var profileBox = el("div");
  append(profileCard, profileBox);
  var sessionCard = card("Session");
  append(sessionCard, el("p", "muted",
    "Your session token is stored in sessionStorage only — it is cleared when this " +
    "browser tab closes and is never written to localStorage. Logging out also " +
    "invalidates the session on the server."));
  append(sessionCard, btn("Log out", "btn-danger", doLogout));
  append(root, profileCard, sessionCard);

  loadInto(profileBox, function () { return api("/v1/auth/me"); }, function (me) {
    me = me || {};
    var user = me.user || state.user || {};
    profileBox.appendChild(table(["Field", "Value"], [
      ["Display name", user.display_name || user.name || "—"],
      ["Email", user.email || "—"],
      ["User ID", el("span", "mono", user.id || "—")],
      ["Account created", fmtDate(user.created_at)]
    ]));
    var orgs = me.organizations || state.organizations || [];
    append(profileBox, el("h3", null, "Your organizations"));
    if (!orgs.length) {
      append(profileBox, emptyState("You do not belong to any organization yet."));
      return;
    }
    profileBox.appendChild(table(["Organization", "Role", "Plan"], orgs.map(function (o) {
      return [o.name || "—", badge(o.role || "—"), badge(o.plan || "—", "badge-gold")];
    })));
  }, "Profile failed to load");
}

/* ---------------- Navigation ---------------- */
var RENDERERS = {
  overview: renderOverview, agents: renderAgents, recognition: renderRecognition,
  feedback: renderFeedback, evaluations: renderEvaluations, analytics: renderAnalytics,
  events: renderEvents, apikeys: renderApiKeys, organizations: renderOrganizations,
  audit: renderAudit, billing: renderBilling, developer: renderDeveloper,
  settings: renderSettings
};
function showSection(name) {
  if (!RENDERERS[name]) name = "overview";
  state.section = name;
  var buttons = document.querySelectorAll("#main-nav .nav-btn");
  buttons.forEach(function (b) {
    if (b.dataset.section === name) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  Object.keys(RENDERERS).forEach(function (key) {
    var sec = document.getElementById("section-" + key);
    if (sec) sec.classList.toggle("active", key === name);
  });
  var root = document.getElementById("section-" + name);
  if (root) RENDERERS[name](root);
  if (window.location.hash !== "#" + name) {
    try { history.replaceState(null, "", "#" + name); } catch (e) { /* file:// */ }
  }
}

/* ---------------- Auth & session ---------------- */
function showAuth() {
  document.getElementById("auth-view").classList.remove("hidden");
  document.getElementById("app-view").classList.add("hidden");
}
function showApp() {
  document.getElementById("auth-view").classList.add("hidden");
  document.getElementById("app-view").classList.remove("hidden");
  syncOrgSwitcher();
  var chip = document.getElementById("user-chip");
  chip.textContent = state.user
    ? (state.user.display_name || state.user.name || state.user.email || "") : "";
  var fromHash = (window.location.hash || "").replace("#", "");
  showSection(RENDERERS[fromHash] ? fromHash : "overview");
}
function syncOrgSwitcher() {
  var sel = document.getElementById("org-switch");
  var wrap = document.getElementById("org-switch-wrap");
  clear(sel);
  state.organizations.forEach(function (o) {
    var opt = el("option", null, o.name || String(o.id));
    opt.value = o.id;
    sel.appendChild(opt);
  });
  if (!state.orgId && state.organizations.length) setOrgId(state.organizations[0].id);
  if (state.orgId) sel.value = state.orgId;
  // The switcher is most useful with multiple orgs, but keep it visible so the
  // active organization is always explicit.
  wrap.classList.toggle("hidden", state.organizations.length === 0);
}
function refreshMe() {
  return api("/v1/auth/me").then(function (me) {
    me = me || {};
    state.user = me.user || state.user;
    if (Array.isArray(me.organizations)) state.organizations = me.organizations;
    if (!state.orgId && state.organizations.length) setOrgId(state.organizations[0].id);
    return me;
  });
}
function adoptSession(data) {
  data = data || {};
  if (data.token) setToken(data.token);
  if (data.user) state.user = data.user;
  if (Array.isArray(data.organizations)) state.organizations = data.organizations;
  if (data.organization && !state.organizations.length) {
    state.organizations = [data.organization];
  }
  if (data.organization && data.organization.id) setOrgId(data.organization.id);
  else if (state.organizations.length && !state.orgId) setOrgId(state.organizations[0].id);
}
function doLogout() {
  api("/v1/auth/logout", { method: "POST", body: {} })
    .catch(function () { /* local logout proceeds regardless */ })
    .then(function () {
      setToken(null);
      setOrgId(null);
      state.user = null;
      state.organizations = [];
      state.agents = [];
      state.rewards = [];
      showAuth();
      toast("Logged out", "Your session token has been cleared.", "ok");
    });
}

function initAuth() {
  var tabLogin = document.getElementById("tab-login");
  var tabRegister = document.getElementById("tab-register");
  var loginForm = document.getElementById("login-form");
  var registerForm = document.getElementById("register-form");
  function selectTab(which) {
    var login = which === "login";
    tabLogin.setAttribute("aria-selected", login ? "true" : "false");
    tabRegister.setAttribute("aria-selected", login ? "false" : "true");
    loginForm.classList.toggle("hidden", !login);
    registerForm.classList.toggle("hidden", login);
  }
  tabLogin.addEventListener("click", function () { selectTab("login"); });
  tabRegister.addEventListener("click", function () { selectTab("register"); });

  loginForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var email = document.getElementById("login-email").value.trim();
    var password = document.getElementById("login-password").value;
    var submit = loginForm.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/auth/login", { method: "POST",
      body: { email: email, password: password } }))
      .then(function (data) {
        adoptSession(data);
        toast("Signed in", email, "ok");
        showApp();
      }).catch(function (err) { toastError(err, "Sign-in failed"); });
  });
  registerForm.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var body = {
      display_name: document.getElementById("reg-name").value.trim(),
      organization_name: document.getElementById("reg-org").value.trim(),
      email: document.getElementById("reg-email").value.trim(),
      password: document.getElementById("reg-password").value
    };
    var submit = registerForm.querySelector("button[type=submit]");
    withBusy(submit, api("/v1/auth/register", { method: "POST", body: body }))
      .then(function (data) {
        adoptSession(data);
        toast("Account created", "Welcome to TreatYourAI.", "ok");
        showApp();
      }).catch(function (err) { toastError(err, "Registration failed"); });
  });
}

function init() {
  initAuth();
  document.querySelectorAll("#main-nav .nav-btn").forEach(function (b) {
    b.addEventListener("click", function () { showSection(b.dataset.section); });
  });
  document.getElementById("logout-btn").addEventListener("click", doLogout);
  document.getElementById("org-switch").addEventListener("change", function (ev) {
    setOrgId(ev.target.value);
    state.agents = [];
    state.rewards = [];
    var org = currentOrg();
    toast("Organization switched", org ? (org.name || "") : "", "ok");
    showSection(state.section);
  });
  if (getToken()) {
    refreshMe().then(function () {
      showApp();
    }).catch(function () {
      // api() already routed a 401 to the auth view; for other failures keep
      // the token and still show the app so sections surface their own errors.
      if (getToken()) showApp(); else showAuth();
    });
  } else {
    showAuth();
  }
}
document.addEventListener("DOMContentLoaded", init);
// Copyright © 2026 Devin B. Royal. All Rights Reserved.
