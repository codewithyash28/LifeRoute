from decimal import Decimal
from fractions import Fraction
from .models import Plan, Scenario, Monthly
from .fx import usd, display, SNAPSHOT
ZERO=Decimal(0)
WEEKS_PER_MONTH=Fraction(52,12)

def month_label(start,offset):
    year,month=map(int,start.split("-"))
    absolute=year*12+month-1+offset
    return f"{absolute//12:04d}-{absolute%12+1:02d}"

def apply_changes(base,changes,month):
    result=dict(base)
    for c in changes:
        if c.from_month<=month and (c.through_month is None or month<=c.through_month):
            for k in Monthly.model_fields:
                v=getattr(c,k)
                if v is not None: result[k]=v
            if c.lose_scholarship:
                result["scholarship_percent"]=ZERO
                result["monthly_grant"]=ZERO
    return result

def project(plan:Plan,scenario:Scenario|None=None):
    convert=lambda a:usd(a,plan.input_currency)
    show=lambda a:display(a,plan.display_currency)
    money=lambda d:{k:format(v,".2f") for k,v in d.items()}
    visual=lambda d:{k:show(v) for k,v in d.items()}
    initial=balance=minimum=convert(plan.initial_savings)
    first_deficit=first_time_issue=None
    due={}
    payments=plan.tuition_schedule if scenario is None or scenario.payment_plan is None else scenario.payment_plan
    for p in payments: due[p.month]=due.get(p.month,ZERO)+p.amount
    rows=[]
    total_income=total_expenses=total_gross=total_scholarship=ZERO
    for i in range(1,plan.duration_months+1):
        m=apply_changes(plan.monthly.model_dump(),plan.baseline_changes,i)
        if scenario: m=apply_changes(m,scenario.changes,i)
        wages=convert(Fraction(m["hourly_wage"])*Fraction(m["weekly_work_hours"])*WEEKS_PER_MONTH)
        support,grant,other_income=(convert(m[k]) for k in ("monthly_support","monthly_grant","monthly_other_income"))
        gross_input=due.get(i,ZERO)
        gross=convert(gross_input)
        discount=min(gross,convert(gross_input*m["scholarship_percent"]/Decimal(100)))
        tuition=gross-discount
        living,transport,other_cost=(convert(m[k]) for k in ("monthly_living_cost","monthly_transport_cost","monthly_other_cost"))
        income=wages+support+grant+other_income
        expenses=tuition+living+transport+other_cost
        net=income-expenses
        opening=balance
        balance+=net
        minimum=min(minimum,balance)
        total_income+=income
        total_expenses+=expenses
        total_gross+=gross
        total_scholarship+=discount+grant
        study,work,other=(m[k] for k in ("weekly_study_hours","weekly_work_hours","weekly_other_hours"))
        total=study+work+other
        work_excess=max(ZERO,work-plan.max_work_hours_week)
        total_excess=max(ZERO,total-plan.max_total_hours_week)
        if balance<ZERO and first_deficit is None: first_deficit=i
        if (work_excess or total_excess) and first_time_issue is None: first_time_issue=i
        amounts=dict(opening_balance=opening,work_income=wages,support=support,cash_grant=grant,
                     other_income=other_income,income=income,gross_tuition=gross,tuition_discount=discount,
                     net_tuition=tuition,living_cost=living,transport_cost=transport,other_cost=other_cost,
                     expenses=expenses,net=net,closing_balance=balance)
        rows.append({"month":i,"label":month_label(plan.start_month,i-1),"is_deficit":balance<ZERO,
                     "scholarship_percent":str(m["scholarship_percent"]),"usd":money(amounts),"display":visual(amounts),
                     "weekly_hours":{"work":str(work),"study":str(study),"other":str(other),"total":str(total),
                                     "work_excess":str(work_excess),"total_excess":str(total_excess),"over_limit":bool(work_excess or total_excess)}})
    amounts=dict(initial_savings=initial,total_income=total_income,total_expenses=total_expenses,
                 gross_tuition=total_gross,total_scholarship_value=total_scholarship,final_balance=balance,
                 minimum_balance=minimum,funding_gap=max(ZERO,-minimum))
    return {"name":scenario.name if scenario else "Baseline","financially_viable":first_deficit is None,
            "time_viable":first_time_issue is None,"feasible":first_deficit is None and first_time_issue is None,
            "first_deficit_month":first_deficit,"first_deficit_label":month_label(plan.start_month,first_deficit-1) if first_deficit else None,
            "first_time_issue_month":first_time_issue,"summary":{"usd":money(amounts),"display":visual(amounts)},"timeline":rows}

def simulate(plan:Plan):
    return {"schema_version":1,"calculation_currency":"USD","input_currency":plan.input_currency,
            "display_currency":plan.display_currency,"exchange_rate_reference_date":SNAPSHOT["reference_date"],
            "assumptions":{"weeks_per_month":"52/12","cashflow_timing":"month-end netting",
                           "scholarship":"tuition percentage plus recurring cash grant; loss removes both",
                           "rounding":"booked lines converted to USD cents, ROUND_HALF_UP; display separately rounded",
                           "limits":"user-defined planning limits, not legal/institutional rules"},
            "baseline":project(plan),"scenarios":[project(plan,s) for s in plan.scenarios]}
