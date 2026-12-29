# LifeRoute · UAE student degree planner

**A positive graduation balance can hide a missed tuition payment.** In the fictional example, losing a scholarship in July leaves a student AED 149.95 short that month even though the year ends in surplus. LifeRoute checks every month, shows the first break and tests adjustments within the student’s own limits.

![LifeRoute showing the July shortfall, timeline and installment option](preview.png)

## Try the example

1. Start the app below. Compare **Original plan** with **Lose scholarship** from month 7. Both the tuition waiver and the monthly grant disappear from that point.
2. Inspect July and open **Compare every month**. Follow the three closing balances and the new tuition dates.
3. Turn off **Consider fee-free installments** to test a spending or work adjustment. Set the maximum cut to zero and the work limit to 10 hours to see the no-solution case.
4. Switch **Show in** to INR. Display conversion leaves the USD decision unchanged. **Enter in** converts the editable amounts, rounding each to two decimals. For a new real plan replace all sample values.
5. Export the selected timeline as CSV. No student account, database or API key is required.

## Run locally

Use Python 3.12 in a virtual environment. The app and API share one origin.

~~~sh
git clone https://github.com/codewithyash28/LifeRoute.git
cd LifeRoute
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS or Linux instead
# source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m uvicorn app:app --host 127.0.0.1 --port 8000
~~~

Open [the planner](http://127.0.0.1:8000/) or [API docs](http://127.0.0.1:8000/docs). For a Python host install requirements.txt and start **python -m uvicorn app:app --host 0.0.0.0 --port $PORT**. Static GitHub Pages cannot run this API. Require HTTPS and request throttling before public use.

## How a recommendation earns its place

[Architecture](docs/ARCHITECTURE.md) · [Team API contract](docs/INTEGRATION.md) · [Engine](backend/engine.py) · [Optimizer](planner.py) · [Sample request for the simulation API](examples/demo-plan.json)

The form sends a constant monthly plan, scenario and constraints to **POST /v1/plan**. Use **POST /v1/simulate** for arbitrary schedules and custom time-bounded changes. The catalog and dated exchange rates are available at **GET /v1/universities** and **GET /v1/exchange-rates**.

- Monthly wages use weekly hours × hourly wage × 52/12. The engine books each component in USD cents with ties rounded away from zero. Monthly income includes wages, support, grants and other income. Expenses include net tuition, living, transport and flexible spending.
- A negative closing balance flags that month. The gap is the deepest cumulative shortfall. Study, work and other weekly commitments are checked against the student’s work and total limits. Defaults are planning assumptions, not legal rules.
- Each tuition bill can optionally be spread over the next three months including the due month, shortened at graduation. Input cents are preserved. Confirm approval, discounts and fees independently.
- The optimizer tries half-hour work increments within both limits. Job loss disables extra shifts. For each schedule the required recurring improvement is the largest shortfall divided by its month index across all months, measured from month one. A binary search finds the smallest affordable cut to flexible spending in input cents. Living, transport and study time are protected.
- Rank feasible candidates by monthly cuts plus the value of additional hours at the entered wage. Ties favor fewer extra hours and then the original billing schedule. The winning plan must pass a full replay. This is the minimum under this specific burden measure and search space. It assumes changes can start in month one. Existing overload is reported for manual review.
- Rates use the [ECB snapshot for 24 December 2026](https://www.ecb.europa.eu/stats/exchange/eurofxref/shared/pdf/2026/12/20261224.pdf), checked 29 December. AED is fixed at 3.6725 per USD by project convention. AED, USD, EUR, JPY, GBP, CNY, CHF, AUD, CAD, HKD, SGD and INR are available. These are fixed reference rates. Monthly netting ignores payment ordering within a month, tax, borrowing costs and investment returns.

## AI, privacy and handoff

The optimizer is deterministic. **Explain this result** requests verified statements from **POST /v1/explain**. Optional Gemini ranks these statements by usefulness. It receives general scenario statements without personal identifiers or financial amounts. Only a valid permutation is accepted. The server supplies the words and figures. Missing configuration, failed calls or invalid output fall back to the local explanation. Set GEMINI_API_KEY and GEMINI_MODEL in the server environment only, using an available generateContent model. Never commit keys. The automated tests use mocked model responses.

This fork integrates Areeba’s [backend branch](https://github.com/Areebaaazam/LifeRoute/tree/areeba-backend) through commit af12a7b. OpenAI Codex implemented the student interface, INR extension, optimizer, optional explanation integration, documentation and additional tests for this fork. The app does not persist submissions. CSV files remain on the downloading device.

University research and presentation remain with Aiman. The [catalog](data/universities.json) is intentionally empty pending verified entries. The [schema](docs/university-record.schema.json) and [fictional fixture](examples/university-record.example.json) describe the handoff. Choosing a preset imports a fee, clears sample scholarship values and offers a monthly living estimate when available. Semester billing defaults to six months. Confirm frequency, course load and eligibility with the institution. The planner provides hypothetical comparisons only.

Use feature branches and review changes before integration with the upstream team repository. Do not publish real student information.
