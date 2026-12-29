# Integration quick reference (v1)

## Endpoints

Run python -m uvicorn app:app from the repository root for the combined planner and simulator. POST /v1/plan takes a plan with empty scenarios and baseline_changes, mode (base, loss, job or split), event (one-based month), cut_limit (monthly amount in input currency) and allow_split (boolean). The result includes baseline, active, status, tested and an optional fix with a verified projection. POST /v1/explain takes the same payload and returns source and text. See planner.py and tests/test_planner.py for examples.

- `GET /health`: health, API version and FX reference date.
- `GET /v1/exchange-rates`: supported currencies, reference date, checked-on date, source and units per USD.
- `GET /v1/universities`: Aiman's catalog, with explicit pending status until verified data arrives.
- `POST /v1/simulate`: pure simulation. Complete input example: [demo-plan.json](../examples/demo-plan.json). Interactive OpenAPI: `http://127.0.0.1:8000/docs`.

### Fejro — browser integration

```javascript
const response = await fetch("http://127.0.0.1:8000/v1/simulate", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(plan)
});
const result = await response.json();
if (!response.ok) throw new Error(JSON.stringify(result.detail));
const timeline = result.baseline.timeline.map(row => ({
  month: row.label,
  income: Number(row.display.income),
  expenses: Number(row.display.expenses),
  balance: Number(row.display.closing_balance),
  deficit: row.is_deficit,
  weeklyHours: row.weekly_hours
}));
```

Calculation amounts are decimal strings. Parse for chart plotting only; do not recompute or round them in JS. Present the currency code beside each figure. `first_deficit_month` is one-based or null; `first_deficit_label` is YYYY-MM or null. Use `financially_viable`, `time_viable` and `feasible` independently. `summary.usd.funding_gap` is the maximum cumulative shortfall, not the final-month shortage. `weekly_hours.over_limit` flags exceeded user-set planning limits.

Both input and display currency are selected separately. Changing display currency only never changes feasibility. To switch input currency, the UI must convert existing input values deliberately or ask the user to re-enter; never reinterpret existing numbers silently. Exchange rates are a planning snapshot, not live rates.

### Yash — optimizer and AI integration

Use the same endpoint to test up to 12 custom scenarios per request. Example:

```json
{"name":"Lose scholarship + reduce spending","changes":[{"from_month":7,"lose_scholarship":true,"monthly_living_cost":"1200"}]}
```

For each candidate, add an entry to `scenarios` and send the entire original plan. Each scenario is independent, starts at the same initial savings, and inherits baseline monthly values and baseline changes. Changes apply in listed order; overlapping later values win. A change starts at `from_month` (inclusive); optional `through_month` is inclusive. Omit the latter for the remainder of the degree. Never silently change the maximum work or study limit to make a fix feasible. Only recommend candidates with `feasible=true`; if none, say no tested candidate works. Rank by an explicitly explained burden/cost objective and constraints (Yash owns these). The API does not recommend extra debt or assert a payment plan is approved.

Payment plan alternative: supply `payment_plan:[{"month":1,"amount":"3000"},...]` as the entire replacement tuition schedule; total nominal gross tuition must exactly equal the baseline, and all due dates must be within the degree. The financial implications of discounts at different times are simulated; real universities must confirm the plan. A scenario can combine payment timing and other changes.

Use only numeric values produced by the API in AI explanations. If AI unavailable, the numerical baseline and scenarios still work without any AI. Validate returned candidate inputs again; do not execute model-produced code.

### Aiman — catalog interface

Populate [data/universities.json](../data/universities.json) with entries following [university-record.schema.json](university-record.schema.json). An example **synthetic** record is in [examples/university-record.example.json](../examples/university-record.example.json); do not copy its amounts into the live catalog. Each actual tuition/fee and scholarship record needs an official source URL, as-of date, program scope, and stated period; living cost estimates must be marked as estimates, ideally with source and range. No guessed policy or student eligibility.

The frontend reads a catalog entry and explicitly adapts the chosen source data into `monthly` and `tuition_schedule`; editable presets are not a promise of fees or scholarships. The planner remains usable without catalog data through manual entry. Aiman and Fejro should agree on the program/semester mapping; credit-based fees require selected credit count. No university values are hardcoded by the backend.

## Failure modes

422 means invalid/missing data; render the field path and ask the student to correct it. 413 means oversized request; limit input. Network/500 errors should show that the simulation could not be calculated, not cached or fabricated numbers. Do not send names, student IDs or documents. API currently binds localhost in setup instructions; a hosted deployment needs HTTPS, explicit origins, proxy request/rate limits and security review.

