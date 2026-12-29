const $ = (id) => document.getElementById(id);
const groups = [
  [
    "Degree & fees",
    [
      ["start", "Start month", "2027-01"],
      ["length", "Months", 12, 120],
      ["initial", "Initial savings", 2200],
      ["fee", "Tuition per bill", 6000],
      ["interval", "Bill every N months", 6, 120],
      ["discount", "Tuition waiver %", 50, 100],
      ["grant", "Monthly grant", 0],
      ["cap", "Max monthly cut", 100],
    ],
  ],
  [
    "Monthly budget",
    [
      ["support", "Support", 1700],
      ["income", "Other income", 0],
      ["living", "Living costs", 1500],
      ["transport", "Transport", 300],
      ["other", "Flexible costs", 250],
      ["wage", "Hourly wage", 30],
    ],
  ],
  [
    "Weekly commitments",
    [
      ["study", "Study hours", 32, 168],
      ["work", "Work hours", 10, 168],
      ["committed", "Other hours", 5, 168],
      ["maxwork", "Work limit", 20, 168],
      ["total", "Total limit", 60, 168],
    ],
  ],
];
const monetary = groups
  .flatMap((g) => g[1])
  .filter((a) => a.length === 3 && a[0] !== "start")
  .map((a) => a[0]);
$("fields").innerHTML = groups
  .map(
    ([title, fields], i) =>
      `<details ${i ? "" : "open"}><summary>${title}</summary><div class="grid">${fields.map(([id, label, v, max]) => `<label>${label}<input required id="${id}" value="${v}" ${id === "start" ? 'type="month" min="2000-01" max="2099-12"' : `type="number" min="${max === 120 ? 1 : 0}" max="${max || 10000000}" step="${max === 120 ? 1 : 0.01}"`}></label>`).join("")}</div></details>`,
  )
  .join("");
let mode = "loss",
  rates,
  unit = "AED",
  seq = 0,
  last,
  request,
  records = [],
  timer;
const date = (s) =>
  new Date(s + "-01T12:00:00Z").toLocaleDateString("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const money = (x, c = $("display").value) =>
  c +
  " " +
  Number(x).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const val = (id) => $(id).value;
function convert(next) {
  if (next === unit) return;
  for (const id of monetary)
    if (val(id) !== "")
      $(id).value = ((Number(val(id)) * rates[next]) / rates[unit]).toFixed(2);
  $("currency").value = unit = next;
}
function payload() {
  const monthly = {};
  for (const [key, id] of Object.entries({
    monthly_support: "support",
    monthly_other_income: "income",
    monthly_grant: "grant",
    monthly_living_cost: "living",
    monthly_transport_cost: "transport",
    monthly_other_cost: "other",
    hourly_wage: "wage",
    weekly_study_hours: "study",
    weekly_work_hours: "work",
    weekly_other_hours: "committed",
    scholarship_percent: "discount",
  }))
    monthly[key] = val(id);
  const tuition_schedule = [];
  for (let month = 1; month <= +val("length"); month += +val("interval"))
    tuition_schedule.push({ month, amount: val("fee") });
  return {
    mode,
    event: +val("event"),
    allow_split: $("split").checked,
    cut_limit: val("cap"),
    plan: {
      start_month: val("start"),
      duration_months: +val("length"),
      input_currency: unit,
      display_currency: val("display"),
      initial_savings: val("initial"),
      monthly,
      tuition_schedule,
      max_work_hours_week: val("maxwork"),
      max_total_hours_week: val("total"),
    },
  };
}
function chart() {
  const a = last.active.timeline,
    b = last.baseline.timeline,
    f = last.fix?.projection.timeline;
  const series = [b, a, ...(f ? [f] : [])];
  const values = series.flat().map((r) => +r.display.closing_balance);
  const lo = Math.min(...values, 0),
    hi = Math.max(...values, 0),
    span = hi - lo || 1;
  const w = Math.max(290, $("chart").clientWidth),
    h = 210;
  const x = (i) =>
      a.length === 1 ? w / 2 : 50 + ((w - 74) * i) / (a.length - 1),
    y = (v) => 15 + ((hi - v) * 155) / span;
  let svg = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Monthly closing balance. Use the month selector for exact values."><rect x="50" y="${y(0)}" width="${w - 74}" height="${170 - y(0)}" fill="#fff1ec"/>`;
  for (let i = 0; i <= 4; i++) {
    const v = hi - (span * i) / 4;
    svg += `<path d="M50 ${y(v)}H${w - 24}" stroke="#dfe8e1"/><text x="44" text-anchor="end" y="${y(v) + 4}" font-size="11" fill="#54665e">${Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(v)}</text>`;
  }
  svg += `<path d="M50 ${y(0)}H${w - 24}" stroke="#8e9a94"/>`;
  series.forEach((rows, j) => {
    const color = ["#839593", "#116451", "#7952d2"][j];
    svg += `<polyline points="${rows.map((r, i) => x(i) + "," + y(+r.display.closing_balance)).join(" ")}" stroke="${color}" stroke-width="${j === 1 ? 3 : 2}" stroke-dasharray="${j === 0 ? "5 4" : j === 2 ? "8 3" : "none"}" fill="none"/>`;
  });
  const ticks = Math.min(a.length, Math.max(2, Math.floor(w / 97)));
  for (let j = 0; j < ticks; j++) {
    const i = ticks === 1 ? 0 : Math.round((j * (a.length - 1)) / (ticks - 1));
    svg += `<text x="${x(i)}" text-anchor="middle" y="195" font-size="11" fill="#536859">${date(a[i].label).replace(" 20", " ’")}</text>`;
  }
  a.forEach((r, i) => {
    svg += `<circle cx="${x(i)}" cy="${y(+r.display.closing_balance)}" r="${r.month === last.active.first_deficit_month ? 6 : a.length > 36 ? 1.8 : 3.5}" fill="${r.is_deficit ? "#c44227" : "#116451"}"><title>${date(r.label)} · ${money(r.display.closing_balance)}</title></circle>`;
  });
  $("chart").innerHTML = svg + "</svg>";
  $("chart").onclick = (e) => {
    const r = $("chart").getBoundingClientRect();
    $("month").value = Math.max(
      0,
      Math.min(
        a.length - 1,
        Math.round(((e.clientX - r.left - 50) / (w - 74)) * (a.length - 1)),
      ),
    );
    inspect();
  };
}
function inspect() {
  if (!last) return;
  const i = +val("month"),
    r = last.active.timeline[i],
    m = r.display,
    t = r.weekly_hours;
  const items = [
    ["Income", money(m.income)],
    ["Expenses", money(m.expenses)],
    ["Net tuition", money(m.net_tuition)],
    ["Closing balance", money(m.closing_balance)],
    ["Study / week", t.study + " h"],
    ["Work / week", t.work + " h"],
    ["Total / week", t.total + " h"],
    [
      "With fix",
      last.fix
        ? money(last.fix.projection.timeline[i].display.closing_balance)
        : "—",
    ],
  ];
  $("detail").innerHTML = items
    .map(
      ([k, v], j) =>
        `<div>${k}<b class="${(j === 3 && r.is_deficit) || (j === 6 && t.over_limit) ? "bad" : ""}">${v}</b></div>`,
    )
    .join("");
}
function ledger() {
  const f = last.fix?.projection.timeline;
  $("basis").textContent =
    val("display") + " · closing balances and tuition after discounts";
  $("rows").replaceChildren();
  last.active.timeline.forEach((r, i) => {
    const row = $("rows").insertRow();
    for (const x of [
      r.label,
      last.baseline.timeline[i].display.closing_balance,
      r.display.closing_balance,
      f?.[i].display.closing_balance,
      r.display.net_tuition,
      f?.[i].display.net_tuition,
    ]) {
      const cell = row.insertCell();
      cell.textContent = x ?? "—";
      if (Number(x) < 0) cell.className = "bad";
    }
  });
}
function displayResult() {
  ledger();
  $("ledger").hidden = false;
  const r = last.active,
    f = last.fix,
    s = r.summary.display;
  $("results").hidden = $("advice").hidden = $("download").disabled = false;
  $("first").textContent = r.first_deficit_label
    ? date(r.first_deficit_label)
    : "None";
  $("first").className = r.first_deficit_label ? "bad" : "";
  $("gap").textContent = money(s.funding_gap);
  $("hours").textContent =
    Math.max(...r.timeline.map((t) => +t.weekly_hours.total)) + " h";
  $("hours").className = r.time_viable ? "" : "bad";
  $("unit").textContent = val("display") + " · month end";
  $("resolved").hidden = !f;
  $("month").replaceChildren(
    ...r.timeline.map(
      (t, i) =>
        new Option(date(t.label) + (t.is_deficit ? " · shortfall" : ""), i),
    ),
  );
  $("month").value =
    (r.first_deficit_month || r.first_time_issue_month || 1) - 1;
  chart();
  inspect();
  $("tag").textContent = f ? "LOWEST TESTED BURDEN" : "PLAN CHECK";
  $("headline").textContent = {
    repair: "A way to stay on track",
    feasible: "This plan stays within your limits",
    no_solution: "No tested fix covers every month",
    overload: "Weekly commitments exceed your limits",
  }[last.status];
  const actions = [];
  if (f?.split)
    actions.push("Request up to three installments per tuition bill");
  if (+f?.extra) actions.push("Work " + f.extra + " more hours per week");
  if (+f?.cut)
    actions.push(
      "Reduce flexible spending by " + money(f.cut, unit) + " per month",
    );
  $("action").textContent = f
    ? actions.join(". ") + ". Start in " + date(r.timeline[0].label) + "."
    : last.status === "feasible"
      ? "No adjustment needed under these assumptions."
      : last.status === "overload"
        ? "Review hours from " +
          date(r.timeline[r.first_time_issue_month - 1].label) +
          ". Study time and your limits stay protected."
        : "Check other funding or payment dates with the university.";
  $("proof").textContent = f
    ? "After changes · " +
      money(f.projection.summary.display.final_balance) +
      " at graduation · no shortfall"
    : "Final balance · " + money(s.final_balance);
  $("reason").textContent = "";
}
function invalidate() {
  seq++;
  last = null;
  $("ledger").hidden = true;
  clearTimeout(timer);
  $("results").hidden = $("advice").hidden = $("download").disabled = true;
}
async function post(path, body) {
  const res = await fetch("/v1/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  const data = await res.json();
  if (!res.ok)
    throw Error(
      Array.isArray(data.detail)
        ? data.detail[0].msg
        : data.detail || "Check your inputs",
    );
  return data;
}
async function run() {
  invalidate();
  if (!rates) return;
  const id = seq;
  $("event").max = val("length") || 120;
  $("event").disabled = mode === "base" || mode === "split";
  if ($("event").disabled)
    $("event").value = Math.min(+val("length") || 1, +val("event") || 1);
  for (const b of document.querySelectorAll("[data-mode]"))
    b.setAttribute("aria-pressed", b.dataset.mode === mode);
  for (const el of [...$("editor").querySelectorAll("input"), $("event")])
    if (!el.validity.valid) {
      if (el.closest("details")) el.closest("details").open = true;
      $("notice").textContent =
        "Check " +
        el.parentElement.textContent.trim() +
        ". " +
        el.validationMessage;
      return;
    }
  request = payload();
  $("notice").textContent = "Calculating…";
  try {
    const data = await post("plan", request);
    if (id !== seq) return;
    last = data;
    $("notice").textContent = "";
    displayResult();
  } catch (e) {
    if (id === seq)
      $("notice").textContent = "Unable to calculate. " + e.message;
  }
}
$("explain").onclick = async () => {
  const id = seq;
  $("reason").textContent = "Preparing explanation…";
  try {
    const r = await post("explain", request);
    if (id === seq) $("reason").textContent = r.source + " · " + r.text;
  } catch {
    if (id === seq)
      $("reason").textContent =
        "Explanation unavailable. The verified plan is unchanged.";
  }
};
$("editor").onsubmit = (e) => {
  e.preventDefault();
  run();
  $("notice").scrollIntoView({ block: "center" });
};
$("editor").oninput = (e) => {
  if (e.target.tagName === "SELECT") return;
  invalidate();
  $("sample").textContent = "Custom assumptions · editable";
  if (e.target.id === "length" && +val("length") >= 1)
    $("event").value = Math.min(+val("length"), +val("event") || 1);
  $("notice").textContent = "Updating…";
  timer = setTimeout(run, 450);
};
$("currency").onchange = () => {
  convert(val("currency"));
  run();
};
$("display").onchange = $("event").onchange = run;
$("month").onchange = inspect;
$("reset").onclick = () => location.reload();
for (const b of document.querySelectorAll("[data-mode]"))
  b.onclick = () => {
    mode = b.dataset.mode;
    run();
  };
$("download").onclick = () => {
  const fields = ["income", "expenses", "net_tuition", "closing_balance"];
  const csv = [
    "month,currency," +
      fields.join(",") +
      ",study_hours,work_hours,total_hours,deficit",
    ...last.active.timeline.map((r) =>
      [
        r.label,
        val("display"),
        ...fields.map((k) => r.display[k]),
        r.weekly_hours.study,
        r.weekly_hours.work,
        r.weekly_hours.total,
        r.is_deficit,
      ].join(","),
    ),
  ].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = "LifeRoute-" + mode + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
window.onresize = () => {
  if (last) chart();
};
async function init() {
  try {
    const fx = await (await fetch("/v1/exchange-rates")).json();
    rates = fx.units_per_usd;
    for (const id of ["currency", "display"]) {
      $(id).replaceChildren(...Object.keys(rates).map((c) => new Option(c, c)));
      $(id).value = "AED";
    }
    $("fx").textContent =
      "ECB snapshot " +
      fx.reference_date +
      " · checked " +
      fx.checked_on +
      ". USD 1 = AED 3.6725. Converted inputs round to cents. Switch display currency to preserve the original amounts.";
    run();
  } catch {
    $("notice").textContent =
      "Could not load rates. Start the LifeRoute API and reload.";
    return;
  }
  try {
    records = (await (await fetch("/v1/universities")).json()).universities;
    for (const [i, r] of records.entries())
      for (const fee of r.tuition)
        if (
          ["per_semester", "per_year", "per_month", "per_credit"].includes(
            fee.period,
          ) &&
          rates[r.currency]
        ) {
          $("school").add(
            new Option(
              r.name + " · " + r.program + " · " + fee.label,
              i + "-" + r.tuition.indexOf(fee),
            ),
          );
        }
    $("catalog").textContent = records.length
      ? "Verify fee dates and waiver terms."
      : "Verified university presets pending. Enter your own fees.";
  } catch {
    $("catalog").textContent = "Catalog unavailable. Use manual entry.";
  }
}
$("school").onchange = () => {
  if (!$("school").selectedIndex) {
    $("catalog").textContent = "Manual fees";
    return;
  }
  const [i, j] = val("school").split("-"),
    r = records[i],
    fee = r.tuition[j];
  let credits = 1;
  if (fee.period === "per_credit") {
    const entered = prompt(
      "Credits per semester (billing every six months)",
      "15",
    );
    if (
      !entered ||
      !Number.isInteger(+entered) ||
      +entered < 1 ||
      +entered > 100
    ) {
      $("school").selectedIndex = 0;
      return;
    }
    credits = +entered;
  }
  convert(r.currency);
  $("fee").value = (Number(fee.amount) * credits).toFixed(2);
  $("interval").value = {
    per_month: 1,
    per_semester: 6,
    per_credit: 6,
    per_year: 12,
  }[fee.period];
  $("grant").value = $("discount").value = 0;
  $("sample").textContent = "Fee preset only · check other inputs";
  $("catalog").textContent =
    fee.checked_on +
    " · " +
    (fee.estimate ? "Estimate. " : "") +
    "Check billing frequency. " +
    r.scholarships.map((s) => s.policy_summary).join(" ");
  const estimate = r.living_costs?.find((x) => x.period === "per_month");
  if (estimate) {
    const apply = document.createElement("button");
    apply.type = "button";
    apply.textContent =
      "Use living estimate · " + money(estimate.amount, r.currency);
    apply.onclick = () => {
      $("living").value = (
        (Number(estimate.amount) * rates[unit]) /
        rates[r.currency]
      ).toFixed(2);
      run();
    };
    $("catalog").append(apply);
  }
  if (/^https:\/\//.test(fee.source_url)) {
    const a = document.createElement("a");
    a.href = fee.source_url;
    a.textContent = " Fee source";
    a.target = "_blank";
    a.rel = "noopener";
    $("catalog").append(a);
  }
  run();
};
init();
