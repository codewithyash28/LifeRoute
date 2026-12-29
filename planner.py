"""Bounded optimization for the constant monthly student form."""
from decimal import Decimal as D
from fractions import Fraction
from typing import Literal
from pydantic import model_validator
from backend.engine import project, WEEKS_PER_MONTH
from backend.models import Plan, Money, Month, Strict, Scenario, Change, Payment
from backend.fx import usd


class Request(Strict):
    plan: Plan
    mode: Literal["base", "loss", "job", "split"] = "base"
    event: Month = 1
    cut_limit: Money = D(0)
    allow_split: bool = False

    @model_validator(mode="after")
    def valid(self):
        if self.plan.scenarios or self.plan.baseline_changes:
            raise ValueError("For custom changes use /v1/simulate")
        if self.event > self.plan.duration_months:
            raise ValueError("Choose an event month within the degree")
        if self.cut_limit > self.plan.monthly.monthly_other_cost:
            raise ValueError("The cut limit cannot exceed flexible spending")
        return self


def installments(plan):
    """Preserve every input cent. Earlier months get the remainder."""
    due = {}
    for payment in plan.tuition_schedule:
        n = min(3, plan.duration_months - payment.month + 1)
        part, remainder = divmod(int(payment.amount * 100), n)
        for offset in range(n):
            i = payment.month + offset
            due[i] = due.get(i, 0) + part + int(offset < remainder)
    if any(value > 1_000_000_000 for value in due.values()):
        return None
    return [Payment(month=i, amount=D(v)/100) for i, v in sorted(due.items())]


def solve(req: Request):
    p, m = req.plan, req.plan.monthly
    base = project(p)
    changes = []
    if req.mode == "loss":
        changes.append(Change(from_month=req.event, lose_scholarship=True))
    if req.mode == "job":
        changes.append(Change(from_month=req.event, weekly_work_hours=0))

    split = installments(p)
    def evaluate(use_split, extra=D(0), cut=D(0)):
        rules = []
        if extra or cut:
            rules.append(Change(from_month=1, weekly_work_hours=m.weekly_work_hours+extra,
                                monthly_other_cost=m.monthly_other_cost-cut))
        rules.extend(changes)
        if not rules and not use_split:
            return base
        return project(p, Scenario(name="Projection", changes=rules,
                                    payment_plan=split if use_split else None))

    using = req.mode == "split"
    if using and split is None:
        raise ValueError("Overlapping installments exceed the payment limit")
    active = evaluate(using)
    out = dict(baseline=base, active=active, fix=None, status="feasible", tested=0)
    if active["feasible"]:
        return out
    if not active["time_viable"]:
        out["status"] = "overload"
        return out

    # Only flexible spending may change. A job loss disables extra shifts.
    cap = min(p.max_work_hours_week-m.weekly_work_hours,
              p.max_total_hours_week-m.weekly_study_hours-m.weekly_other_hours-m.weekly_work_hours)
    steps = 0 if req.mode == "job" or not m.hourly_wage else max(0, int(cap*2))
    conv = lambda x: usd(x,p.input_currency)
    wages = lambda h: conv(Fraction(h)*Fraction(m.hourly_wage)*WEEKS_PER_MONTH)
    initial_wage = wages(m.weekly_work_hours)
    spending = conv(m.monthly_other_cost)
    best = None
    options = [using]
    if req.allow_split and not using and split:
        options.append(True)
    for use_split in options:
        candidate = active if use_split == using else evaluate(True)
        # The same monthly improvement must cover every negative prefix.
        required = max([D(0)] + [-D(r["usd"]["closing_balance"])/r["month"]
                                  for r in candidate["timeline"]])
        for step in range(steps+1):
            out["tested"] += 1
            extra = D(step)/2
            gain = wages(m.weekly_work_hours+extra)-initial_wage
            def enough(cents):
                return gain + spending - conv(m.monthly_other_cost-D(cents)/100) >= required
            lo, hi = 0, int(req.cut_limit*100)
            if not enough(hi):
                continue
            while lo < hi:
                mid = (lo+hi)//2
                if enough(mid):
                    hi = mid
                else:
                    lo = mid+1
            cut = D(lo)/100
            burden = cut + extra*m.hourly_wage*D(52)/12
            rank = (burden, extra, use_split != using)
            if best is None or rank < best[0]:
                best = (rank, extra, cut, use_split)
    if best:
        _, extra, cut, choice = best
        repaired = evaluate(choice, extra, cut)
        if repaired["feasible"]:
            out.update(status="repair",fix=dict(extra=str(extra),cut=f"{cut:.2f}",
                       split=choice and not using, projection=repaired))
            return out
    out["status"] = "no_solution"
    return out
