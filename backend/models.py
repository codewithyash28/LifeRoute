from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Currency = Literal["AED","USD","EUR","JPY","GBP","CNY","CHF","AUD","CAD","HKD","SGD","INR"]
Money = Annotated[Decimal,Field(ge=0,le=10_000_000,max_digits=10,decimal_places=2,allow_inf_nan=False)]
Hours = Annotated[Decimal,Field(ge=0,le=168,max_digits=5,decimal_places=2,allow_inf_nan=False)]
Percent = Annotated[Decimal,Field(ge=0,le=100,max_digits=5,decimal_places=2,allow_inf_nan=False)]
Month = Annotated[int,Field(strict=True,ge=1,le=120)]
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Payment(Strict):
    month: Month
    amount: Money

class Monthly(Strict):
    monthly_support: Money = Decimal(0)
    monthly_grant: Money = Decimal(0)
    monthly_other_income: Money = Decimal(0)
    hourly_wage: Money = Decimal(0)
    weekly_work_hours: Hours = Decimal(0)
    weekly_study_hours: Hours = Decimal(0)
    weekly_other_hours: Hours = Decimal(0)
    monthly_living_cost: Money = Decimal(0)
    monthly_transport_cost: Money = Decimal(0)
    monthly_other_cost: Money = Decimal(0)
    scholarship_percent: Percent = Decimal(0)

class Change(Strict):
    from_month: Month
    through_month: Month | None = None
    lose_scholarship: bool = False
    monthly_support: Money | None = None
    monthly_grant: Money | None = None
    monthly_other_income: Money | None = None
    hourly_wage: Money | None = None
    weekly_work_hours: Hours | None = None
    weekly_study_hours: Hours | None = None
    weekly_other_hours: Hours | None = None
    monthly_living_cost: Money | None = None
    monthly_transport_cost: Money | None = None
    monthly_other_cost: Money | None = None
    scholarship_percent: Percent | None = None

    @model_validator(mode="after")
    def validate_change(self):
        if self.through_month is not None and self.through_month < self.from_month:
            raise ValueError("through_month must be at least from_month")
        if self.lose_scholarship and (self.scholarship_percent is not None or self.monthly_grant is not None):
            raise ValueError("scholarship loss cannot also set scholarship/grant")
        if not self.lose_scholarship and all(getattr(self,k) is None for k in Monthly.model_fields):
            raise ValueError("at least one change required")
        return self

class Scenario(Strict):
    name: Annotated[str,Field(min_length=1,max_length=80,pattern=r"\S")]
    changes: list[Change] = Field(default_factory=list,max_length=120)
    payment_plan: list[Payment] | None = Field(default=None,max_length=120)
    @model_validator(mode="after")
    def validate_scenario(self):
        if not self.changes and self.payment_plan is None:
            raise ValueError("provide changes or payment_plan")
        return self

class Plan(Strict):
    start_month: Annotated[str,Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")]
    duration_months: Month
    input_currency: Currency = "AED"
    display_currency: Currency = "AED"
    initial_savings: Money = Decimal(0)
    monthly: Monthly
    tuition_schedule: list[Payment] = Field(default_factory=list,max_length=120)
    max_work_hours_week: Hours = Decimal(20)
    max_total_hours_week: Hours = Decimal(60)
    baseline_changes: list[Change] = Field(default_factory=list,max_length=120)
    scenarios: list[Scenario] = Field(default_factory=list,max_length=12)
    @model_validator(mode="after")
    def validate_plan(self):
        if self.max_work_hours_week > self.max_total_hours_week:
            raise ValueError("max work hours cannot exceed max total hours")
        if any(p.month > self.duration_months for p in self.tuition_schedule):
            raise ValueError("tuition month outside degree")
        names=[s.name.casefold().strip() for s in self.scenarios]
        if len(set(names)) != len(names) or "baseline" in names:
            raise ValueError("scenario names must be unique; Baseline is reserved")
        def check(changes):
            for c in changes:
                if c.from_month > self.duration_months or (c.through_month is not None and c.through_month > self.duration_months):
                    raise ValueError("change month outside degree")
        check(self.baseline_changes)
        total=sum((p.amount for p in self.tuition_schedule), Decimal(0))
        for s in self.scenarios:
            check(s.changes)
            if s.payment_plan is not None:
                if any(p.month > self.duration_months for p in s.payment_plan):
                    raise ValueError("payment month outside degree")
                if sum((p.amount for p in s.payment_plan),Decimal(0)) != total:
                    raise ValueError("payment plan must preserve total gross tuition")
        return self
