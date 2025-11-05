import streamlit as st
import pandas as pd
import os
from datetime import datetime, timedelta

st.set_page_config(page_title="Timesheet / Rota App", layout="wide")

DATA_FILE = "timesheet.csv"

# Initialize data file
if not os.path.exists(DATA_FILE):
    df = pd.DataFrame(columns=["WeekStart","Date","Employee","StartTime","FinishTime","BreakMinutes","HoursWorked","Notes"])
    df.to_csv(DATA_FILE, index=False)

df = pd.read_csv(DATA_FILE)

st.title("⏱️ Timesheet / Rota App")

# --- Week selection / display ---
st.sidebar.header("Week & Settings")
default_week_start = (pd.Timestamp.today() - pd.Timedelta(days=pd.Timestamp.today().weekday())).date()
week_start = st.sidebar.date_input("Week start (Monday)", value=default_week_start)
auto_break_threshold = st.sidebar.number_input("Auto-break threshold (hours)", min_value=1.0, max_value=24.0, value=6.0, step=0.5)
auto_break_minutes = st.sidebar.number_input("Auto-break minutes when over threshold", min_value=0, max_value=240, value=30, step=5)

# Role: simple mode (Add entries / View)
mode = st.sidebar.radio("Mode", ["View Week", "Add Entry", "Export / Import"])

# Filter dataframe for this week
df["Date"] = pd.to_datetime(df["Date"], errors='coerce')
week_end = pd.to_datetime(week_start) + pd.Timedelta(days=6)
df_week = df[(df["Date"] >= pd.to_datetime(week_start)) & (df["Date"] <= week_end)].copy()

if mode == "View Week":
    st.header(f"Timesheet for week starting {week_start}")
    # Show aggregated hours per employee
    if df_week.empty:
        st.info("No entries for this week yet.")
    else:
        df_week_display = df_week.copy()
        # Show columns without WeekStart
        st.subheader("Entries")
        st.dataframe(df_week_display[["Date","Employee","StartTime","FinishTime","BreakMinutes","HoursWorked","Notes"]].sort_values(["Employee","Date"]))
        # Weekly totals per employee
        totals = df_week.groupby("Employee")["HoursWorked"].sum().reset_index().rename(columns={"HoursWorked":"TotalHoursThisWeek"})
        st.subheader("Weekly totals by employee")
        st.dataframe(totals)
        st.markdown("**Summary (Total hours):**")
        for r in totals.itertuples():
            st.write(f"- {r.Employee}: {r.TotalHoursThisWeek:.2f} hours")

elif mode == "Add Entry":
    st.header("Add a timesheet entry")
    with st.form("entry_form", clear_on_submit=True):
        date = st.date_input("Date", value=pd.to_datetime(week_start))
        employee = st.text_input("Employee Name")
        col1, col2 = st.columns(2)
        with col1:
            start_time = st.time_input("Start Time", value=datetime.strptime("09:00","%H:%M").time())
        with col2:
            end_time = st.time_input("Finish Time", value=datetime.strptime("17:00","%H:%M").time())
        notes = st.text_area("Notes (optional)", max_chars=300)
        use_auto_break = st.checkbox("Auto-detect break based on hours threshold", value=True)
        break_minutes = 0
        submitted = st.form_submit_button("Add Entry")
        if submitted:
            if not employee:
                st.warning("Please enter employee name")
            else:
                # compute hours worked
                start_dt = datetime.combine(pd.to_datetime(date), start_time)
                end_dt = datetime.combine(pd.to_datetime(date), end_time)
                if end_dt < start_dt:
                    # assume finish next day
                    end_dt += pd.Timedelta(days=1)
                total_seconds = (end_dt - start_dt).total_seconds()
                total_hours = total_seconds / 3600.0
                if use_auto_break and total_hours >= float(auto_break_threshold):
                    break_minutes = int(auto_break_minutes)
                # compute worked hours after break
                worked_hours = max(0, (total_seconds - break_minutes*60) / 3600.0)
                # save to CSV
                new_row = {
                    "WeekStart": pd.to_datetime(week_start).strftime("%Y-%m-%d"),
                    "Date": pd.to_datetime(date).strftime("%Y-%m-%d"),
                    "Employee": employee,
                    "StartTime": start_dt.strftime("%H:%M"),
                    "FinishTime": end_dt.strftime("%H:%M"),
                    "BreakMinutes": break_minutes,
                    "HoursWorked": round(worked_hours,2),
                    "Notes": notes
                }
                df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
                df.to_csv(DATA_FILE, index=False)
                st.success(f"Added entry for {employee} on {date} — {worked_hours:.2f} hours (break {break_minutes} min)")

elif mode == "Export / Import":
    st.header("Export or Import Timesheet Data")
    st.subheader("Download CSV for week")
    if df_week.empty:
        st.info("No entries for this week.")
    else:
        csv = df_week.to_csv(index=False).encode("utf-8")
        st.download_button("Download week CSV", data=csv, file_name=f"timesheet_week_{str(week_start)}.csv")
    st.subheader("Upload CSV to append entries (must match columns)")
    uploaded = st.file_uploader("Upload CSV", type=["csv"])
    if uploaded:
        uploaded_df = pd.read_csv(uploaded)
        # basic validation
        required_cols = set(["WeekStart","Date","Employee","StartTime","FinishTime","BreakMinutes","HoursWorked","Notes"])
        if required_cols.issubset(set(uploaded_df.columns)):
            df = pd.concat([df, uploaded_df], ignore_index=True)
            df.to_csv(DATA_FILE, index=False)
            st.success("Uploaded and appended entries")
        else:
            st.error("CSV missing required columns. See template.")
    st.markdown("You can also download the full master CSV below:")
    full_csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("Download full timesheet CSV", data=full_csv, file_name="timesheet_all.csv")

st.sidebar.markdown("---")
st.sidebar.info("Notes:\n- Auto-break settings control how breaks are auto-applied.\n- Use Admin role in your inventory app to make shared edits if needed.")