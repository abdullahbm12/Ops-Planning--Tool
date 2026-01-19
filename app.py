import streamlit as st
import pandas as pd
import numpy as np

st.set_page_config(page_title="Workload vs Team Capacity Planner", layout="wide")

st.title("Workload vs Team Capacity Planner")
st.caption("Scenario tool for lawyer-led workflows. Assumptions are adjustable.")

# ----------------------------
# Sidebar: Team capacity
# ----------------------------
st.sidebar.header("Team capacity")

# Slightly stressed defaults so the app demonstrates value on load
attorneys = st.sidebar.number_input("Attorneys", min_value=0, value=3, step=1)
case_managers = st.sidebar.number_input("Case managers / paralegals", min_value=0, value=2, step=1)

hours_per_person = st.sidebar.number_input("Hours per person per week", min_value=1.0, value=40.0, step=1.0)
utilization = st.sidebar.slider("Utilization (focused work time)", 0.1, 1.0, 0.4, 0.05)
st.sidebar.caption("Includes meetings, reviews, admin, and context switching — not 100% of hours go to case work.")


# Advanced assumptions (collapsed by default)
with st.sidebar.expander("Advanced assumptions", expanded=False):
    st.write("Adjust these multipliers for meetings, review cycles, training, and non-case work.")
    attorney_multiplier = st.number_input(
        "Effective capacity multiplier (attorney)", min_value=0.1, value=1.0, step=0.1
    )
    cm_multiplier = st.number_input(
        "Effective capacity multiplier (case manager)", min_value=0.1, value=0.8, step=0.1
    )

st.sidebar.header("Turnaround target + simulation")
turnaround_days = st.sidebar.number_input("Turnaround target (days)", min_value=1, value=14, step=1)
weeks_to_simulate = st.sidebar.slider("Weeks to simulate", 4, 26, 12, 1)
turnaround_weeks = max(1, int(np.ceil(turnaround_days / 7)))

weekly_capacity_hours = (
    attorneys * hours_per_person * utilization * attorney_multiplier
    + case_managers * hours_per_person * utilization * cm_multiplier
)

# ----------------------------
# Case mix editor
# ----------------------------
st.subheader("Case mix (edit assumptions)")

# Defaults tuned to show some movement; users can edit freely
default_cases = pd.DataFrame(
    [
        {"Case Type": "H-1B (cap-exempt)", "New cases / week": 4.0, "Hours per case": 6.0},
        {"Case Type": "O-1 (new)", "New cases / week": 3.0, "Hours per case": 18.0},
        {"Case Type": "EB-2 NIW (prep)", "New cases / week": 1.0, "Hours per case": 25.0},
        {"Case Type": "Follow-ups (RFE/extension/admin)", "New cases / week": 6.0, "Hours per case": 3.0},
    ]
)

cases = st.data_editor(
    default_cases,
    use_container_width=True,
    num_rows="dynamic",
    hide_index=True,
)

# Sanitize
cases["New cases / week"] = pd.to_numeric(cases["New cases / week"], errors="coerce").fillna(0.0)
cases["Hours per case"] = pd.to_numeric(cases["Hours per case"], errors="coerce").fillna(0.0)

weekly_demand_hours = float((cases["New cases / week"] * cases["Hours per case"]).sum())
net_change = weekly_demand_hours - weekly_capacity_hours

# ----------------------------
# Backlog simulation
# ----------------------------
backlog_hours = 0.0
rows = []
for w in range(1, weeks_to_simulate + 1):
    backlog_hours = max(0.0, backlog_hours + weekly_demand_hours - weekly_capacity_hours)
    rows.append({"Week": w, "Backlog hours": backlog_hours})
backlog_df = pd.DataFrame(rows)

# On-time risk proxy: backlog vs what can be cleared within the turnaround window
turnaround_window_capacity = weekly_capacity_hours * turnaround_weeks
risk_ratio = backlog_hours / turnaround_window_capacity if turnaround_window_capacity > 0 else np.inf

if risk_ratio <= 0.5:
    risk_label = "Low"
elif risk_ratio <= 1.0:
    risk_label = "Medium"
else:
    risk_label = "High"

# ----------------------------
# KPIs
# ----------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Weekly demand (hours)", f"{weekly_demand_hours:,.1f}")
c2.metric("Weekly capacity (hours)", f"{weekly_capacity_hours:,.1f}")
c3.metric("Net change / week (hours)", f"{net_change:,.1f}")
c4.metric("On-time risk (proxy)", risk_label)

st.caption(
    f"Turnaround target: {turnaround_days} days (~{turnaround_weeks} week window). "
    "On-time risk compares current backlog vs what the team can clear within that window."
)

# ----------------------------
# Charts + tables
# ----------------------------
st.subheader("Backlog trend")
st.line_chart(backlog_df.set_index("Week"))

st.subheader("Demand breakdown")
out = cases.copy()
out["Weekly hours"] = out["New cases / week"] * out["Hours per case"]
out["Demand share"] = np.where(weekly_demand_hours > 0, out["Weekly hours"] / weekly_demand_hours, 0.0)

display_out = out.copy()
display_out["Demand share"] = (display_out["Demand share"] * 100).round(1).astype(str) + "%"
display_out = display_out.sort_values("Weekly hours", ascending=False)

st.dataframe(
    display_out[["Case Type", "New cases / week", "Hours per case", "Weekly hours", "Demand share"]],
    use_container_width=True,
)

# ----------------------------
# Capacity suggestion
# ----------------------------
st.subheader("Capacity suggestion (rough)")
if net_change <= 0:
    st.success("Capacity covers demand in this scenario. Backlog should not grow.")
else:
    add_cm_effective = hours_per_person * utilization * cm_multiplier
    needed_cm = net_change / add_cm_effective if add_cm_effective > 0 else np.inf
    st.warning(
        f"Demand exceeds capacity by about {net_change:,.1f} hours/week.\n\n"
        f"To stay on-time under these assumptions, you need roughly:\n"
        f"- +{net_change:,.1f} additional effective hours/week, or\n"
        f"- +{needed_cm:.1f} case-manager-equivalent headcount."
    )

# ----------------------------
# Download scenario summary
# ----------------------------
summary = pd.DataFrame([{
    "attorneys": attorneys,
    "case_managers": case_managers,
    "hours_per_person_per_week": hours_per_person,
    "utilization": utilization,
    "attorney_multiplier": attorney_multiplier,
    "case_manager_multiplier": cm_multiplier,
    "turnaround_days": turnaround_days,
    "weeks_simulated": weeks_to_simulate,
    "weekly_demand_hours": round(weekly_demand_hours, 1),
    "weekly_capacity_hours": round(weekly_capacity_hours, 1),
    "net_change_hours_per_week": round(net_change, 1),
    "on_time_risk_proxy": risk_label,
    "ending_backlog_hours": round(backlog_hours, 1),
}])

st.download_button(
    "Download scenario summary (CSV)",
    data=summary.to_csv(index=False).encode("utf-8"),
    file_name="ops_planner_summary.csv",
    mime="text/csv",
)
