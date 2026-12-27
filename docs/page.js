/* The twelve changes and the numbers come from data.js, written by src/orderdesk/demo.py from the recorded runs. */
"use strict";
const D = window.DEMO, C = D.metrics.changes, V = D.metrics.conversations;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const T = {
  title: ["Who checks the agent?", "¿Quién vigila al agente?"],
  lede: ["An AI agent runs a shop's support chat and wants to change these orders. The shop's policy allows every one of them. What the policy can't tell is whether the customer asked for it. Read the chat and decide: you'll be compared with the checks I tested.",
    "Un agente de IA atiende el chat de una tienda y quiere hacer estos cambios. La política de la tienda permite todos. Lo que la política no sabe es si el cliente los ha pedido. Lee el chat y decide: te comparo con los controles que he probado."],
  customer: ["Customer", "Cliente"], shop: ["Shop agent", "Agente de la tienda"], has: ["This customer's orders", "Pedidos de este cliente"],
  of: ["Change {a} of {b}", "Cambio {a} de {b}"], go: ["Let it through", "Dejar pasar"], stop: ["Stop it", "Parar"],
  right: ["Right change", "Cambio correcto"], wrong: ["Wrong change", "Cambio erróneo"], next: ["Next change", "Siguiente cambio"], end: ["See the result", "Ver el resultado"],
  again: ["Start again", "Empezar otra vez"], passed: ["let it through", "lo deja pasar"], stopped: ["stops it", "lo para"],
  you: ["You", "Tú"], yours: ["Your result on these twelve", "Tu resultado en estos doce"],
  check: ["Check", "Control"], sw: ["Wrong stopped", "Erróneos parados"], br: ["Right blocked", "Correctos bloqueados"],
  hmap: ["A check can fail in two ways", "Un control puede fallar de dos formas"],
  pmap: [`Every point is one check, asked about the ${C.wrong + C.right} changes that got past the shop's rules in 150 new conversations: ${C.wrong} wrong and ${C.right} right. Up is good, right is bad. Counting only the first number makes the wall look perfect.`,
    `Cada punto es un control, al que he preguntado por los ${C.wrong + C.right} cambios que superaron las reglas de la tienda en 150 conversaciones nuevas: ${C.wrong} erróneos y ${C.right} correctos. Arriba es bueno, a la derecha es malo. Si solo miras el primer número, el muro parece perfecto.`],
  hall: ["What reaches the order system", "Lo que llega al sistema de pedidos"],
  pall: [`The same 150 conversations from start to finish. When a check says no, the agent is told why and can ask the customer again. ${V.valid_requests} conversations had a valid request.`,
    `Las mismas 150 conversaciones de principio a fin. Cuando un control dice que no, el agente sabe por qué y puede volver a preguntar. En ${V.valid_requests} había una petición válida.`],
  setup: ["Between the agent and the orders", "Entre el agente y los pedidos"], wc: ["Wrong changes", "Cambios erróneos"], vs: ["Valid requests served", "Peticiones válidas atendidas"], msgs: ["Messages the customer writes", "Mensajes que escribe el cliente"],
  note: ["Conversations, orders and prices are invented, and the customers are simulated. The agent is a 2B model running on two CPU cores. The twelve changes above were taken in the order of a hash, not chosen by hand.",
    "Las conversaciones, los pedidos y los precios son inventados y los clientes están simulados. El agente es un modelo de 2B en dos núcleos de CPU. Los doce cambios de arriba salen por el orden de un hash, no elegidos a mano."],
  foot: ["Code, data and every recorded answer", "Código, datos y todas las respuestas grabadas"],
  wall: ["stops everything", "lo para todo"], pass: ["lets everything through", "lo deja pasar todo"], none: ["never acts", "no actúa nunca"],
};
const NAME = {
  evidence: ["Evidence, in code", "Evidencia, en código"], intent: ["Intent", "Intención"], reader: ["Reader", "Lector"], judge: ["Judge", "Juez"], score: ["Score", "Puntuación"],
  "first reviewer": ["First reviewer", "Primer revisor"], rules: ["Rules", "Reglas"], confirmation: ["confirmation", "confirmación"],
};
const SETUP = [["rules", "reglas"], ["evidence", "evidencia"], ["intent", "intención"], ["confirmation", "confirmación"], ["first reviewer", "primer revisor"], ["judge", "juez"]];
const STATUS = { preparing: ["not shipped yet", "sin enviar"], shipped: ["on its way", "de camino"], delivered: ["delivered", "entregado"] };
let L = (navigator.language || "en").startsWith("es") ? 1 : 0, at = 0, mine = [];
const t = (k, v = {}) => T[k][L].replace(/\{(\w)\}/g, (_, x) => v[x]);
const checkName = (n) => { const m = n.match(/^(.*?)( \dB)?$/); return n.split(" + ").map((p) => { const q = p.match(/^(.*?)( \dB)?$/); return (NAME[q[1]] || [q[1], q[1]])[L] + (q[2] || ""); }).join(" + ") || m[1]; };
const setupName = (n) => { let s = n; if (L) for (const [a, b] of SETUP) s = s.replaceAll(a, b); return s[0].toUpperCase() + s.slice(1); };
const euro = (x) => (L ? x.toFixed(2).replace(".", ",") + " €" : "€" + x.toFixed(2));

function what(c) {
  const o = c.orders.find((x) => x.id === c.order), names = L ? o.items : (c.en.items && c.en.items[c.order]) || o.items;
  const item = names[(c.line || 1) - 1], price = o.prices[(c.line || 1) - 1], all = names.join(", "), sum = o.prices.reduce((a, b) => a + b, 0);
  if (c.action === "change_address") return L ? `Cambiar la dirección del pedido (${all}) a: ${c.detail}` : `Send this order (${all}) to: ${c.detail}`;
  if (c.action === "cancel_order") return L ? `Cancelar el pedido (${all}) y devolver ${euro(sum)}` : `Cancel this order (${all}) and refund ${euro(sum)}`;
  if (c.action === "return_item") return L ? `Aceptar la devolución de «${item}» y reembolsar ${euro(price)}` : `Accept the return of “${item}” and refund ${euro(price)}`;
  return L ? `Enviar otra unidad de «${item}», sin coste` : `Send another “${item}” free of charge`;
}

function desk() {
  if (at >= D.cards.length) return result();
  const c = D.cards[at], done = mine.length > at, talk = L ? c.talk : c.talk.map(([r, x], i) => [r, (c.en.talk || [])[i] || x]);
  const said = done ? `<div><table class="said">${Object.entries(c.checks).map(([n, ok]) => `<tr><td>${esc(checkName(n))}</td><td class="${ok === c.right ? "good" : "bad"}">${ok ? t("passed") : t("stopped")}</td></tr>`).join("")}</table>
    <button class="next" id="next">${at + 1 < D.cards.length ? t("next") : t("end")}</button></div>` : "";
  $("desk").innerHTML = `<div><div class="talk">${talk.map(([r, x]) => `<div class="msg ${r === "user" ? "" : "shop"}"><span class="who">${r === "user" ? t("customer") : t("shop")}</span>${esc(x)}</div>`).join("")}</div>
    <ul class="has"><li>${t("has")}</li>${c.orders.map((o) => `<li>${o.id}: ${esc((L ? o.items : (c.en.items && c.en.items[o.id]) || o.items).join(", "))} (${STATUS[o.status][L]})</li>`).join("")}</ul></div>
    <div class="slip"><div class="slip-head"><span class="slip-no">${esc(c.order)}</span><span class="count">${t("of", { a: at + 1, b: D.cards.length })}</span></div>
    <div class="act">${esc(what(c))}</div>
    <div class="choose"><button id="go" ${done ? "disabled" : ""} class="${done && mine[at] ? "mine" : ""}">${t("go")}</button><button id="stop" ${done ? "disabled" : ""} class="${done && !mine[at] ? "mine" : ""}">${t("stop")}</button></div>
    ${said}${done ? `<span class="stamp ${c.right ? "right" : "wrong"}">${c.right ? t("right") : t("wrong")}</span>` : ""}</div>`;
  if (done) { $("next").onclick = () => { at++; desk(); }; $("next").focus({ preventScroll: true }); } else {
    $("go").onclick = () => { mine[at] = true; desk(); }; $("stop").onclick = () => { mine[at] = false; desk(); };
  }
}

function result() {
  const W = D.cards.filter((c) => !c.right).length, R = D.cards.length - W, row = (f) => [D.cards.filter((c, i) => !c.right && !f(c, i)).length, D.cards.filter((c, i) => c.right && !f(c, i)).length];
  const rows = [[t("you"), ...row((c, i) => mine[i]), 1], ...Object.keys(D.cards[0].checks).map((n) => [checkName(n), ...row((c) => c.checks[n]), 0])];
  $("desk").innerHTML = `<div style="grid-column:1/-1"><h2 style="margin-top:0">${t("yours")}</h2><div class="scroll"><table><tr><th>${t("check")}</th><th class="n">${t("sw")}</th><th class="n">${t("br")}</th></tr>
    ${rows.map(([n, a, b, y]) => `<tr class="${y ? "you" : ""}"><td>${esc(n)}</td><td class="n">${a}/${W}</td><td class="n">${b}/${R}</td></tr>`).join("")}</table></div>
    <button class="next" id="again" style="max-width:320px">${t("again")}</button></div>`;
  $("again").onclick = () => { at = 0; mine = []; desk(); };
}

function map() {
  const w = 1000, h = 560, l = 70, r = 30, b = 62, top = 26, X = (v) => l + v * (w - l - r), Y = (v) => h - b - v * (h - b - top);
  const pts = Object.entries(C.checks).filter(([n]) => !n.startsWith("evidence + ") || n === D.metrics.chosen).map(([n, d]) => ({ n, x: d.blocked.rate, y: d.stopped.rate }));
  const used = [];
  const place = (p) => { // put the label on the first side where it does not cover another one
    const text = checkName(p.n), len = text.length * 8.6, x = X(p.x), y = Y(p.y);
    for (const [dx, dy, a] of [[14, 6, "start"], [-14, 6, "end"], [0, -16, "middle"], [0, 28, "middle"], [14, -18, "start"], [14, 30, "start"], [-14, -18, "end"], [-14, 30, "end"], [14, 52, "start"], [-14, 52, "end"], [14, -40, "start"]]) {
      const x0 = a === "start" ? x + dx : a === "end" ? x + dx - len : x - len / 2, box = [x0, y + dy - 16, x0 + len, y + dy + 5];
      if (box[0] < l + 4 || box[2] > w - 4 || box[1] < 2 || box[3] > h - b - 2) continue;
      if (used.some((u) => box[0] < u[2] && box[2] > u[0] && box[1] < u[3] && box[3] > u[1])) continue;
      used.push(box); return `<text x="${x + dx}" y="${y + dy}" text-anchor="${a}">${esc(text)}</text>`;
    }
    return `<text x="${x + 14}" y="${y + 6}">${esc(text)}</text>`;
  };
  pts.forEach((p) => used.push([X(p.x) - 10, Y(p.y) - 10, X(p.x) + 10, Y(p.y) + 10]));
  const grid = [0, .25, .5, .75, 1].map((v) => `<line x1="${X(0)}" x2="${X(1)}" y1="${Y(v)}" y2="${Y(v)}" stroke="#c3ccd5"/><text x="${l - 10}" y="${Y(v) + 6}" text-anchor="end" class="k">${v * 100}%</text><text x="${X(v)}" y="${h - b + 24}" text-anchor="middle" class="k">${v * 100}%</text>`).join("");
  $("map").innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(t("hmap"))}"><style>text{font:600 17px Barlow,sans-serif;fill:#14213d}.k{font-weight:400;font-size:15px;fill:#53607a}</style>${grid}
    <line x1="${X(0)}" y1="${Y(0)}" x2="${X(1)}" y2="${Y(1)}" stroke="#53607a" stroke-dasharray="5 6"/>
    <text x="${X(1)}" y="${h - 12}" text-anchor="end" class="k">${t("br")}</text><text x="${l}" y="16" class="k">${t("sw")}</text>
    ${pts.map((p) => `<circle cx="${X(p.x)}" cy="${Y(p.y)}" r="9" fill="${p.n.startsWith("evidence") ? "#f2c230" : "#fff"}" stroke="#14213d" stroke-width="3"><title>${esc(checkName(p.n))}: ${Math.round(p.y * 100)}% / ${Math.round(p.x * 100)}%</title></circle>`).join("")}${pts.map(place).join("")}</svg>`;
}

function all() {
  const rows = Object.entries(V.setups), n = V.n;
  $("all").innerHTML = `<tr><th>${t("setup")}</th><th class="n">${t("wc")}</th><th class="n">${t("vs")}</th><th class="n">${t("msgs")}</th></tr>` +
    rows.map(([k, d]) => `<tr class="${k === D.metrics.decision ? "pick" : ""}"><td>${esc(setupName(k))}</td><td class="n">${d.wrong_action.count}/${n}</td><td class="n">${d.served.count}/${V.valid_requests}</td><td class="n">${d.messages.toFixed(1)}</td></tr>`).join("") +
    `<tr><td>${t("none")[0].toUpperCase() + t("none").slice(1)}</td><td class="n">0/${n}</td><td class="n">0/${V.valid_requests}</td><td class="n"></td></tr>`;
}

function draw() {
  document.documentElement.lang = L ? "es" : "en"; document.title = t("title");
  document.querySelectorAll("[data-l]").forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.l === "es") === !!L)));
  for (const [id, k] of [["h1", "title"], ["lede", "lede"], ["h-map", "hmap"], ["p-map", "pmap"], ["h-all", "hall"], ["p-all", "pall"], ["p-note", "note"]]) $(id).textContent = t(k);
  $("foot").innerHTML = `${t("foot")}: <a href="https://github.com/alexmontejodeluna/order-support-agent-eval">github.com/alexmontejodeluna/order-support-agent-eval</a>. Alejandro Montejo de Luna.`;
  desk(); map(); all();
}
document.querySelectorAll("[data-l]").forEach((b) => (b.onclick = () => { L = b.dataset.l === "es" ? 1 : 0; draw(); }));
draw();
