# LifeRoute · one-page architecture

~~~mermaid
flowchart TB
    S[Student] --> UI[Responsive planner and monthly chart]
    UI -->|GET rates and catalog| API[FastAPI · app.py]
    FX[ECB snapshot + fixed AED rate] --> API
    CAT[Verified university records when available] --> API
    UI -->|POST /v1/plan| API
    API --> V[Typed plan and constraint checks]
    V --> E[USD cash flow and weekly hours]
    E --> O[Compare billing dates, extra hours and spending cuts]
    O --> R[Replay winner through the same engine]
    R -->|Verified results| UI
    UI -->|POST /v1/explain| F[Verified explanation statements]
    F --> G[Optional Gemini ordering]
    G --> Q{Valid ordering?}
    Q -->|Yes| UI
    Q -->|No or unavailable| L[Local explanation]
    L --> UI
    UI --> CSV[Student download]
~~~

The browser sends planning inputs to the calculation server. The application does not store them. Model ordering receives only general statements. Raw financial values, credentials and calculation authority stay outside the model.

The separate **/v1/simulate** route supports custom schedules. Both paths use the same engine. Aiman’s catalog is a data dependency only for presets.
