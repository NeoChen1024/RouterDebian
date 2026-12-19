"use strict";
// Keep the WAN history in the page only: the server holds no history.
const HISTORY = 300;
const history = [];
let last = null;
let sensorsOpen = false;

const $ = (id) => document.getElementById(id);

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function bits(v) {
  if (v === null || v === undefined) return "–";
  const u = ["bit/s", "kbit/s", "Mbit/s", "Gbit/s", "Tbit/s"];
  let i = 0;
  while (v >= 1000 && i < u.length - 1) { v /= 1000; i++; }
  return v.toFixed(v < 10 && i > 0 ? 2 : v < 100 && i > 0 ? 1 : 0) + " " + u[i];
}

function packets(v) {
  if (v === null || v === undefined) return "–";
  if (v >= 1e6) return (v / 1e6).toFixed(2) + " Mpps";
  if (v >= 1e3) return (v / 1e3).toFixed(1) + " kpps";
  return Math.round(v) + " pps";
}

function bytes(v) {
  if (v === null || v === undefined) return "–";
  const u = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"];
  let i = 0;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return v.toFixed(i ? 1 : 0) + " " + u[i];
}

function count(v) { return v === null || v === undefined ? "–" : Math.round(v).toLocaleString("en-US"); }

function bytesPerSecond(v) { return v === null || v === undefined ? "–" : bytes(v) + "/s"; }

function num(v, d) { return v === null || v === undefined ? "–" : v.toFixed(d); }

function duration(s) {
  if (s === null || s === undefined) return "–";
  const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  return (d ? d + "d " : "") + h + "h " + m + "m";
}

function age(s) {
  if (s < 120) return Math.round(s) + " s";
  if (s < 7200) return Math.round(s / 60) + " min";
  return duration(s);
}

function drawChart() {
  const c = $("wan-chart");
  const w = c.clientWidth, h = c.clientHeight, r = window.devicePixelRatio || 1;
  if (c.width !== w * r) { c.width = w * r; c.height = h * r; }
  const g = c.getContext("2d");
  g.setTransform(r, 0, 0, r, 0, 0);
  g.clearRect(0, 0, w, h);
  const max = Math.max(1, ...history.map((p) => Math.max(p.rx, p.tx)));
  const style = getComputedStyle(document.documentElement);
  g.fillStyle = style.getPropertyValue("--muted");
  g.font = "11px system-ui, sans-serif";
  g.fillText(bits(max), 4, 12);
  for (const [key, color] of [["rx", "--rx"], ["tx", "--tx"]]) {
    g.strokeStyle = style.getPropertyValue(color);
    g.lineWidth = 1.5;
    g.beginPath();
    history.forEach((p, i) => {
      const x = w - (history.length - 1 - i) * (w / (HISTORY - 1));
      const y = h - 2 - (p[key] / max) * (h - 18);
      i ? g.lineTo(x, y) : g.moveTo(x, y);
    });
    g.stroke();
  }
}

function renderWan(s) {
  const w = s.wan;
  const rated = s.interval_ms !== null;
  $("wan-rx").textContent = rated ? bits(w.rx_bps) : "–";
  $("wan-tx").textContent = rated ? bits(w.tx_bps) : "–";
  $("wan-rx-pps").textContent = rated ? packets(w.rx_pps) : "–";
  $("wan-tx-pps").textContent = rated ? packets(w.tx_pps) : "–";
  if (rated) {
    history.push({ rx: w.rx_bps, tx: w.tx_bps });
    if (history.length > HISTORY) history.shift();
  }
  const notes = [];
  if (!w.interfaces.length) notes.push("No WAN interface is configured (--wan).");
  else notes.push("Sum of " + w.interfaces.join(", ") + ". Since interface creation: down " + bytes(w.rx_bytes) + ", up " + bytes(w.tx_bytes) + ".");
  if (w.missing.length) notes.push("Missing: " + w.missing.join(", ") + ".");
  if (rated && w.no_rate.length) notes.push("No rate this second: " + w.no_rate.join(", ") + ".");
  const n = $("wan-note");
  n.textContent = notes.join(" ");
  n.className = "note" + (w.missing.length ? " bad" : "");
  drawChart();
}

function renderRoutes(s) {
  const tb = $("routes").tBodies[0];
  tb.replaceChildren();
  const types = { 1: "unicast", 6: "blackhole", 7: "unreachable", 8: "prohibit" };
  for (const r of s.routes) {
    const tr = el("tr");
    tr.append(el("td", "IPv" + r.family), el("td", r.table === 254 ? "main" : String(r.table)), el("td", types[r.type] || String(r.type)));
    const hops = r.hops.map((h) => (h.gateway ? "via " + h.gateway + " " : "") + (h.dev ? "dev " + h.dev : "")).join("; ");
    tr.append(el("td", hops || (r.nh_id ? "nexthop id " + r.nh_id : "–")), el("td", r.metric === null ? "–" : String(r.metric)));
    tb.append(tr);
  }
  if (!s.routes.length) {
    const tr = el("tr");
    const td = el("td", "No default route.", "down");
    td.colSpan = 5;
    tr.append(td);
    tb.append(tr);
  }
}

function tile(label, value, extra) {
  const t = el("div", null, "tile");
  t.append(el("div", label, "label"), el("div", value, "value"));
  if (extra) t.append(extra);
  return t;
}

function renderSystem(s) {
  const y = s.system, box = $("system");
  const tiles = [];
  const bars = el("div", null, "bars");
  for (const p of y.cpus_percent) {
    const b = el("span");
    b.style.height = Math.max(1, p || 0) + "%";
    b.title = num(p, 0) + " %";
    bars.append(b);
  }
  tiles.push(tile("CPU", num(y.cpu_percent, 0) + " %", y.cpus_percent.length > 1 ? bars : null));
  if (y.load) tiles.push(tile("Load (1, 5, 15 min)", y.load.map((v) => v.toFixed(2)).join(" ")));
  tiles.push(tile("Interrupts", count(y.interrupts_per_s) + " /s"));
  tiles.push(tile("Softirqs", count(y.softirqs_per_s) + " /s"));
  tiles.push(tile("Context switches", count(y.context_switches_per_s) + " /s"));
  const m = y.memory;
  if (m.total_kib) tiles.push(tile("Memory used", bytes((m.total_kib - (m.available_kib || 0)) * 1024) + " / " + bytes(m.total_kib * 1024)));
  if (y.conntrack_count !== null) tiles.push(tile("Conntrack", y.conntrack_count + (y.conntrack_max ? " / " + y.conntrack_max : "")));
  tiles.push(tile("Uptime", duration(y.uptime_s)));
  if (y.temperatures.length) {
    // One tile: a router can have many sensors, and the highest value is the one to watch.
    const top = y.temperatures.reduce((a, b) => (b.celsius > a.celsius ? b : a));
    const list = el("details", null, "sensors");
    list.open = sensorsOpen;
    list.addEventListener("toggle", () => { sensorsOpen = list.open; });
    list.append(el("summary", y.temperatures.length + " sensors"));
    for (const t of y.temperatures) list.append(el("div", t.name + ": " + t.celsius.toFixed(1) + " °C"));
    tiles.push(tile("Temperature, highest (" + top.name + ")", top.celsius.toFixed(1) + " °C", list));
  }
  box.replaceChildren(...tiles);
}

function stateCell(i) {
  if (!i.up) return el("td", "admin down", "dim");
  if (i.oper === "up" || (i.oper === "unknown" && i.lower_up)) return el("td", i.oper === "up" ? "up" : "up (no oper state)", "up");
  return el("td", i.oper, i.oper === "down" || i.oper === "lowerlayerdown" ? "down" : "other");
}

function renderInterfaces(s) {
  const showDown = $("show-down").checked;
  const wan = new Set(s.wan ? s.wan.interfaces : []);
  const tb = $("interfaces").tBodies[0];
  const rows = [];
  for (const i of s.interfaces) {
    if (!showDown && !wan.has(i.name) && (!i.up || !i.lower_up)) continue;
    const tr = el("tr", null, wan.has(i.name) ? "wanrow" : "");
    tr.append(el("td", i.name + (i.parent ? " @" + i.parent : i.parent_netnsid !== null ? " @netns " + i.parent_netnsid : "")), el("td", i.kind || "", "dim"), stateCell(i));
    tr.append(el("td", bits(i.rx_bps), "num"), el("td", bits(i.tx_bps), "num"));
    tr.append(el("td", num(i.rx_pps, 0), "num"), el("td", num(i.tx_pps, 0), "num"));
    const err = (i.rx_errors ?? 0) + (i.tx_errors ?? 0), drop = (i.rx_dropped ?? 0) + (i.tx_dropped ?? 0);
    tr.append(el("td", String(err), "num" + (err ? " other" : " dim")), el("td", String(drop), "num" + (drop ? " other" : " dim")));
    const a = i.addrs
      .filter((x) => x.scope !== 253)
      .map((x) => x.addr + "/" + x.prefix + (x.peer ? " peer " + x.peer : "") + (x.deprecated ? " (deprecated)" : "") + (x.tentative ? " (tentative)" : "") + (x.dad_failed ? " (DAD failed)" : ""));
    tr.append(el("td", a.join("  "), "addrs"));
    rows.push(tr);
  }
  tb.replaceChildren(...rows);
}

// WireGuard starts a new handshake about every 2 minutes while there is traffic. An older handshake means that the
// session has no recent traffic, or that the peer does not answer.
const HANDSHAKE_OLD_S = 180;

function renderWireGuard(v, collector) {
  const box = $("wireguard-box");
  box.hidden = !collector && !v.wireguard;
  const notes = [];
  if (collector && !collector.connected) notes.push("Collector not connected" + (collector.error ? ": " + collector.error : "."));
  if (v.wireguard && v.wireguard.error) notes.push(v.wireguard.error);
  $("wireguard-note").textContent = notes.join(" ");
  const rows = [];
  const now = Date.now() / 1000;
  for (const d of v.wireguard ? v.wireguard.devices : []) {
    for (const p of d.peers) {
      const tr = el("tr");
      tr.append(el("td", d.name + (d.listen_port ? " :" + d.listen_port : "")));
      const key = el("td", p.public_key.slice(0, 8) + "…", "addrs");
      key.title = p.public_key;
      tr.append(key, el("td", p.endpoint || "–", "addrs"), el("td", p.allowed_ips.join("  "), "addrs"));
      if (p.latest_handshake_s === null) tr.append(el("td", "never", "down"));
      else {
        const ago = Math.max(0, now - p.latest_handshake_s);
        tr.append(el("td", age(ago) + " ago", ago > HANDSHAKE_OLD_S ? "other" : "up"));
      }
      tr.append(el("td", bits(p.rx_bps), "num"), el("td", bits(p.tx_bps), "num"));
      rows.push(tr);
    }
  }
  $("wireguard").tBodies[0].replaceChildren(...rows);
}

function stateClass(state, good) {
  if (!state) return "dim";
  return good.some((g) => state === g || state.startsWith(g + "/")) ? "up" : "other";
}

// One table: a title, the column names, and rows of cells. A cell is text, or [text, class].
function smallTable(title, columns, rows) {
  const frag = document.createDocumentFragment();
  frag.append(el("h3", title + " (" + rows.length + ")"));
  const table = el("table");
  const head = el("tr");
  for (const c of columns) head.append(el("th", c));
  const thead = el("thead");
  thead.append(head);
  const tbody = el("tbody");
  for (const r of rows) {
    const tr = el("tr");
    for (const c of r) tr.append(Array.isArray(c) ? el("td", c[0], c[1]) : el("td", c));
    tbody.append(tr);
  }
  table.append(thead, tbody);
  frag.append(table);
  return frag;
}

function renderFrr(v) {
  const f = v.frr;
  $("frr-box").hidden = !f;
  if (!f) return;
  $("frr-note").textContent = f.errors.join(" ");
  const parts = [];
  if (f.bgp.length) {
    parts.push(smallTable("BGP", ["Peer", "Name", "AS", "Family", "State", "Up", "Prefixes in / out"], f.bgp.map((p) => [
      p.peer, [p.description || p.hostname || "", "dim"], p.remote_as === null ? "–" : String(p.remote_as), [p.family, "dim"],
      [p.state || "–", stateClass(p.state, ["Established"])],
      p.state === "Established" && p.uptime_ms !== null ? age(p.uptime_ms / 1000) : "–",
      (p.prefixes_received ?? "–") + " / " + (p.prefixes_sent ?? "–"),
    ])));
  }
  if (f.ospf.length) {
    parts.push(smallTable("OSPF", ["Router ID", "Interface", "State", "Up"], f.ospf.map((n) => [
      n.router_id, n.interface || "", [n.state || "–", stateClass(n.state, ["Full", "2-Way"])],
      n.uptime_ms === null ? "–" : age(n.uptime_ms / 1000),
    ])));
  }
  if (f.ospf6.length) {
    parts.push(smallTable("OSPFv3", ["Router ID", "Interface", "State", "In state"], f.ospf6.map((n) => [
      n.router_id || "–", n.interface || "", [n.state || "–", stateClass(n.state, ["Full", "2-Way"])], n.duration || "–",
    ])));
  }
  if (f.bfd.length) {
    parts.push(smallTable("BFD", ["Peer", "Interface", "Status", "Up"], f.bfd.map((p) => [
      p.peer || "–", p.interface || "", [p.status || "–", stateClass(p.status, ["up"])],
      p.status === "up" && p.uptime_s !== null ? age(p.uptime_s) : "–",
    ])));
  }
  if (!parts.length) parts.push(el("p", "No BGP, OSPF or BFD neighbor.", "dim"));
  $("frr").replaceChildren(...parts);
}

function renderNft(v) {
  const n = v.nft;
  $("nft-box").hidden = !n;
  if (!n) return;
  const showZero = $("nft-zero").checked;
  const notes = [];
  if (n.error) notes.push(n.error);
  if (n.excluded) notes.push(n.excluded + " rules left out by nft-exclude.");
  const unnamed = n.rules.filter((r) => r.comment === null).length;
  if (unnamed) notes.push(unnamed + " rules have no comment: the page shows their handle, which changes when the table is loaded again.");
  const shown = n.rules.filter((r) => showZero || r.packets > 0);
  if (shown.length < n.rules.length) notes.push((n.rules.length - shown.length) + " rules with no packets are hidden.");
  $("nft-note").textContent = notes.join(" ");
  $("nft-note").className = "note" + (n.error ? " bad" : "");
  const rows = shown.map((r) => {
    const tr = el("tr");
    tr.append(el("td", r.family + " " + r.table, "dim"), el("td", r.chain));
    tr.append(el("td", r.comment === null ? "#" + r.handle : r.comment, r.comment === null ? "other" : ""));
    tr.append(el("td", num(r.pps, 0), "num"), el("td", bits(r.bps), "num"), el("td", count(r.packets), "num"), el("td", bytes(r.bytes), "num"));
    return tr;
  });
  $("nft").tBodies[0].replaceChildren(...rows);
}

function renderVrrp(s) {
  const rows = s.vrrp.map((r) => {
    const tr = el("tr");
    tr.append(el("td", r.interface), el("td", r.parent || "", "dim"), el("td", "IPv" + r.family), el("td", String(r.vrid)));
    const state = r.master ? el("td", "MASTER", "up") : el("td", "BACKUP or FAULT", "other");
    tr.append(state, el("td", r.addresses.join("  "), "addrs"));
    return tr;
  });
  if (!rows.length) {
    const tr = el("tr");
    const td = el("td", "No VRRP interface (keepalived use_vmac).", "dim");
    td.colSpan = 6;
    tr.append(td);
    rows.push(tr);
  }
  $("vrrp").tBodies[0].replaceChildren(...rows);
}

function renderDisks(s) {
  const rows = s.disks.map((d) => {
    const tr = el("tr");
    tr.append(el("td", d.name), el("td", bytesPerSecond(d.read_bytes_per_s), "num"), el("td", bytesPerSecond(d.write_bytes_per_s), "num"));
    tr.append(el("td", num(d.reads_per_s, 0), "num"), el("td", num(d.writes_per_s, 0), "num"), el("td", d.busy_percent === null ? "–" : d.busy_percent.toFixed(0) + " %", "num"));
    return tr;
  });
  $("disks").tBodies[0].replaceChildren(...rows);
}

// Schema versions of the sections that this page knows (contract/README.md). An unknown section is ignored.
const KNOWN_SCHEMA = { wan: 1, routes: 1, vrrp: 1, interfaces: 1, system: 1, disks: 1, wireguard: 1, frr: 1, nft: 1 };

// The snapshot has an envelope and a map of sections. The render functions take a flat view: one key for the data
// of each section, and interval_ms of the "wan" section.
function render(s) {
  if (s.host && $("host").textContent !== s.host) {
    $("host").textContent = s.host;
    document.title = s.host;
  }
  const v = { interval_ms: s.sections.wan ? s.sections.wan.interval_ms : null };
  const skipped = [];
  for (const [name, sec] of Object.entries(s.sections)) {
    // A newer schema can have fields with another meaning: this page does not show such a section.
    if (KNOWN_SCHEMA[name] && sec.schema > KNOWN_SCHEMA[name]) skipped.push(name + " (schema " + sec.schema + ")");
    else v[name] = sec.data;
  }
  const st = $("status");
  if (st.className === "status") st.textContent = skipped.length ? "live; this page does not know " + skipped.join(", ") : "live";
  last = v;
  // A section that the server does not send (disabled, or no collector) hides its box.
  for (const name of ["wan", "routes", "vrrp", "system", "disks", "interfaces"]) $(name + "-box").hidden = !v[name];
  if (v.wan) renderWan(v);
  if (v.routes) renderRoutes(v);
  if (v.vrrp) renderVrrp(v);
  renderWireGuard(v, s.collector);
  renderFrr(v);
  renderNft(v);
  if (v.system) renderSystem(v);
  if (v.disks) renderDisks(v);
  if (v.interfaces) renderInterfaces(v);
}

function connect() {
  const st = $("status");
  const es = new EventSource("events");
  es.onopen = () => { st.textContent = "live"; st.className = "status"; };
  es.onmessage = (e) => render(JSON.parse(e.data));
  es.onerror = () => { st.textContent = "disconnected, retrying"; st.className = "status bad"; };
}

$("show-down").addEventListener("change", () => last && renderInterfaces(last));
$("nft-zero").addEventListener("change", () => last && renderNft(last));
window.addEventListener("resize", drawChart);
connect();
