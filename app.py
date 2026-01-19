import streamlit as st
import pandas as pd
import numpy as np

st.set_page_config(page_title="Operations Planning Tool", layout="wide")

st.title("Workload vs Team Capacity Planner")
st.caption("Scenario tool for lawyer-led workflows. Assumptions are adjustable.")

DEFAULT_SLA_DAYS = 14  # 2-week turnaround planning window

# Sidebar: Team capacity
st.sidebar.header("Team capacity")
attorneys = st.sidebar.number_input("Attorneys", min_value=0, value=6, step=1)
case_managers = st.sidebar.number_input("Case managers / paralegals", min_value=0, value=4, step=1)

hours_per_person = st.sidebar.number_input("Hours per person per week", min_value=1.0, value=40.0, step=1.0)
utilization = st.sidebar.slider("Utilization (focused work time)", 0.1, 1.0, 0.7, 0.05)

st.sidebar.subheader("Role effectiveness (assumptions)")
attorney_weight = st.sidebar.number_input("Attorney weight", min_value=0.1, value=1.0, step=0.1)
cm_weight = st.sidebar.number_input("Case manager weight", min_value=0.1, value=0.8, step=0.1)

weekly_capacity_hours = (
    attorneys * hours_per_person * utilization * attorney_weight
    + case_managers * hours_per_person * utilization * cm_weight
)

st.sidebar.header("Turnaround target + simulation")
turnaround_days = st.sidebar.number_input("Target turnaround (days)", min_value=1, value=DEFAULT_SLA_DAYS, step=1)
weeks_to_simulate = st.sidebar.slider("Weeks to simulate", 4, 26, 12, 1)
turnaround_weeks = max(1, int(np.ceil(turnaround_days / 7)))

# Case mix editor
st.subheader("Case mix (edit assumptions)")
default_cases = pd.DataFrame(
    [
        {"Case Type": "H-1B (cap-exempt)", "New cases / week": 3.0, "Hours per case": 6.0},
        {"Case Type": "O-1 (new)", "New cases / week": 2.0, "Hours per case": 18.0},
        {"Case Type": "EB-2 NIW (prep)", "New cases / week": 1.0, "Hours per case": 25.0},
        {"Case Type": "Follow-ups (RFE/extension/admin)", "New cases / week": 4.0, "Hours per case": 3.0},
    ]
)

cases = st.data_editor(default_cases, use_container_width=True, num_rows="dynamic", hide_index=True)
cases["New cases / week"] = pd.to_numeric(cases["New cases / week"], errors="coerce").fillna(0.0)
cases["Hours per case"] = pd.to_numeric(cases["Hours per case"], errors="coerce").fillna(0.0)

weekly_demand_hours = float((cases["New cases / week"] * cases["Hours per case"]).sum())
net_change = weekly_demand_hours - weekly_capacity_hours

# Backlog simulation
backlog_hours = 0.0
rows = []
for w in range(1, weeks_to_simulate + 1):
    backlog_hours = max(0.0, backlog_hours + weekly_demand_hours - weekly_capacity_hours)
    rows.append({"Week": w, "Backlog hours": backlog_hours})
backlog_df = pd.DataFrame(rows)

turnaround_window_capacity = weekly_capacity_hours * turnaround_weeks
risk_ratio = backlog_hours / turnaround_window_capacity if turnaround_window_capacity > 0 else np.inf
risk_label = "Low" if risk_ratio <= 0.5 else "Medium" if risk_ratio <= 1.0 else "High"

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Weekly demand (hours)", f"{weekly_demand_hours:,.1f}")
c2.metric("Weekly capacity (hours)", f"{weekly_capacity_hours:,.1f}")
c3.metric("Net change / week (hours)", f"{net_change:,.1f}")
c4.metric("On-time risk (proxy)", risk_label)

st.caption(f"Turnaround window ~{turnaround_weeks} week(s). "
    "If backlog grows beyond what can be processed within that window, on-time risk trends higher.")

st.subheader("Backlog trend")
st.line_chart(backlog_df.set_index("Week"))

st.subheader("Demand breakdown")
out = cases.copy()
out["Weekly hours"] = out["New cases / week"] * out["Hours per case"]
out["% of demand"] = np.where(weekly_demand_hours > 0, out["Weekly hours"] / weekly_demand_hours, 0.0)
st.dataframe(out.sort_values("Weekly hours", ascending=False), use_container_width=True)

st.subheader("Capacity suggestion (rough)")
if net_change <= 0:
    st.success("Capacity covers demand in this scenario. Backlog should not grow.")
else:
    add_cm_effective = hours_per_person * utilization * cm_weight
    needed_cm = net_change / add_cm_effective if add_cm_effective > 0 else np.inf
    st.warning(
        f"Demand exceeds capacity by about {net_change:,.1f} hours/week.\n\n"
        f"Roughly {needed_cm:.1f} additional case-manager-equivalent headcount would close the gap "
        f"under current assumptions."
    )
