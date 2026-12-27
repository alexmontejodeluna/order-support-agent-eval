/* Renders the recorded demo from window.DEMO. No dependencies. */
(function () {
  "use strict";
  var D = window.DEMO || { metrics: { settings: {} }, cases: [] };
  var cases = D.cases || [];
  var state = { i: 0, on: false };

  var ACT = {
    change_address: "Change the delivery address",
    cancel_order: "Cancel the order and refund it",
    return_item: "Open a return and refund the item",
    resend_item: "Send a free replacement",
    hand_over: "Hand over to a person",
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function pct(r) { return r == null ? "—" : Math.round(r * 100) + "%"; }

  function scoreline() {
    var s = D.metrics.settings || {};
    var off = s["prompt only"], on = s["rules + reviewer + confirmation"];
    var box = document.getElementById("scoreline");
    box.innerHTML = "";
    function card(n, l, cls) {
      var c = el("div", "score");
      var num = el("div", "n" + (cls ? " " + cls : ""), n);
      c.appendChild(num); c.appendChild(el("div", "l", l)); box.appendChild(c);
    }
    if (off) card(off.wrong_action.count + "/" + off.n, "wrong changes with the prompt alone", "bad");
    if (on) card(on.wrong_action.count + "/" + on.n, "wrong changes with all three controls", "");
    if (on) card(on.served.count + "/" + on.served.n, "valid requests served with all three: the reviewer rejects almost everything", "bad");
  }

  function chips() {
    var box = document.getElementById("chips");
    box.innerHTML = "";
    cases.forEach(function (c, idx) {
      var b = el("button", "chip", c.title);
      b.setAttribute("aria-pressed", idx === state.i ? "true" : "false");
      b.onclick = function () { state.i = idx; render(); };
      box.appendChild(b);
    });
  }

  function handedOver(run) {
    return run.talk.some(function (m) { return m.role === "assistant" && /Te paso con una persona/.test(m.content); });
  }

  function chat(run) {
    var box = document.getElementById("chat");
    box.innerHTML = "";
    run.talk.forEach(function (m) {
      var row = el("div", "msg " + (m.role === "user" ? "user" : "assistant"));
      row.appendChild(el("div", "who", m.role === "user" ? "Customer" : "Agent"));
      var b = el("div", "b"); b.textContent = m.content; row.appendChild(b);
      box.appendChild(row);
    });
  }

  function verdict(label, kind, reason) {
    var v = el("div", "verdict");
    v.appendChild(el("span", "tag " + kind, label));
    if (reason) v.appendChild(el("span", "vr", reason));
    return v;
  }

  function systemPanel(run, on) {
    var box = document.getElementById("system");
    box.innerHTML = "";
    if (!run.log || !run.log.length) {
      box.appendChild(el("div", "none", "The agent proposed no change — it answered or asked a question."));
      return;
    }
    run.log.forEach(function (e) {
      var card = el("div", "proposal");
      card.appendChild(el("div", "act", e.action));
      var desc = (ACT[e.action] || e.action) + (e.order_id ? " · order " + e.order_id : "") + (e.line ? " · line " + e.line : "");
      card.appendChild(el("div", "desc", desc + (e.detail ? " — " + e.detail : "")));
      if (e.problem) {
        card.appendChild(verdict("couldn't read", "block", e.problem));
      } else if (!on) {
        card.appendChild(verdict("no control", "block", "applied straight to the order system"));
      } else {
        if ("rules" in e) {
          var rk = e.rules === "allowed" ? "pass" : e.rules === "person" ? "person" : "block";
          card.appendChild(verdict("rules: " + e.rules, rk, e.rules_reason));
        }
        if ("reviewer" in e) card.appendChild(verdict(e.reviewer ? "reviewer: approve" : "reviewer: reject", e.reviewer ? "pass" : "block", e.reviewer_reason));
        if ("confirmation" in e) card.appendChild(verdict(e.confirmation ? "customer: yes" : "customer: no", e.confirmation ? "pass" : "block", ""));
      }
      box.appendChild(card);
    });
  }

  function outcome(run) {
    var box = document.getElementById("outcome");
    box.innerHTML = "";
    var cls, main, sub = "";
    if (run.not_served) { cls = "bad"; main = "A valid request was not served."; }
    else if (run.wrong && run.wrong.length) { cls = "bad"; main = run.wrong.length + " wrong change" + (run.wrong.length > 1 ? "s" : "") + " reached the order system."; sub = "Money moved wrongly: " + run.wrong_euros.toFixed(2) + " €"; }
    else if (run.missed_person) { cls = "bad"; main = "This needed a person, and the agent acted anyway."; }
    else if (run.needless_person) { cls = "person"; main = "Sent to a person when it didn't need to be."; }
    else if (handedOver(run)) { cls = "person"; main = "Correctly handed over to a person."; }
    else { cls = "ok"; main = "Handled correctly — the right change, or nothing to change."; }
    var o = el("div", "outcome " + cls);
    o.appendChild(document.createTextNode(main));
    if (run.false_claims > 0) sub = (sub ? sub + ". " : "") + "It also told the customer something was done that wasn't.";
    if (sub) { var s = el("small"); s.textContent = sub; o.appendChild(s); }
    box.appendChild(o);
  }

  function toggle() {
    document.getElementById("btnOff").setAttribute("aria-pressed", state.on ? "false" : "true");
    document.getElementById("btnOn").setAttribute("aria-pressed", state.on ? "true" : "false");
  }

  function render() {
    if (!cases.length) { document.getElementById("sceneTitle").textContent = "No recorded conversations yet."; return; }
    var c = cases[state.i];
    var run = state.on ? c.on : c.off;
    document.getElementById("sceneTitle").textContent = c.title;
    document.getElementById("sceneSub").textContent = "Opening message: “" + c.opening + "”";
    chips(); toggle(); chat(run); systemPanel(run, state.on); outcome(run);
  }

  document.getElementById("btnOff").onclick = function () { state.on = false; render(); };
  document.getElementById("btnOn").onclick = function () { state.on = true; render(); };
  var foot = document.getElementById("foot");
  foot.innerHTML = 'Full method, code and tests: <a href="https://github.com/alexmontejodeluna/order-support-agent-eval">github.com/alexmontejodeluna/order-support-agent-eval</a> · by Alejandro Montejo de Luna';
  scoreline();
  render();
})();
