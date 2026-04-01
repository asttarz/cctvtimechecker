"""
Streamlit app: Multi-DVR CCTV <-> Actual Time Converter

Features:
- Enter a known pair: Actual time and CCTV time to compute offset
- Enter actual incident time and convert to CCTV timestamp to check
- Save offsets per DVR to a local JSON file (dvr_offsets.json)
- Load / apply saved DVR offsets

Run:
    pip install streamlit
    streamlit run cctv1.py
"""

import streamlit as st
from datetime import datetime, date, time, timedelta
import json
import os

# Always resolve the offsets file relative to this script, regardless of CWD
OFFSETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dvr_offsets.json")

st.set_page_config(page_title="CCTV Time Converter", layout="wide")
st.title("📼 CCTV ↔ Time Checker by Amardeep ITO")


# ── Helper functions ────────────────────────────────────────────────────────

def format_dt(dt: datetime) -> str:
    """Format to HH:MM (seconds are not captured, so don't show them)."""
    return dt.strftime("%Y-%m-%d %H:%M")


def format_timedelta(td: timedelta) -> str:
    total = int(td.total_seconds())
    sign = "-" if total < 0 else "+"
    total = abs(total)
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds:
        parts.append(f"{seconds}s")
    return sign + (" ".join(parts) if parts else "0s")


def time_selector(label: str, key_prefix: str, default_val: time) -> time:
    """
    Dropdown-based time selector (hour + minute) to avoid mobile keyboard popups.
    Returns a time object at minute precision.
    """
    st.write(label)
    c1, c2 = st.columns(2)
    hours = [f"{h:02d}" for h in range(24)]
    minutes = [f"{m:02d}" for m in range(60)]
    with c1:
        h_sel = st.selectbox("Hour", hours, index=default_val.hour, key=f"{key_prefix}_hour")
    with c2:
        m_sel = st.selectbox("Minute", minutes, index=default_val.minute, key=f"{key_prefix}_minute")
    return time(int(h_sel), int(m_sel))


def load_offsets() -> dict:
    if not os.path.exists(OFFSETS_FILE):
        return {}
    try:
        with open(OFFSETS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_offsets(obj: dict):
    with open(OFFSETS_FILE, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


# ── Initialise session state keys ───────────────────────────────────────────

if "applied_offset_seconds" not in st.session_state:
    st.session_state["applied_offset_seconds"] = None


# ── DVR management panel ────────────────────────────────────────────────────

offsets = load_offsets()

st.subheader("🗂️ Saved DVR Offsets")

dvr_names = list(offsets.keys())
dvr_choice = st.selectbox(
    "Load saved DVR",
    ["-- none --"] + dvr_names,
    key="dvr_choice",
)

if dvr_choice != "-- none --":
    info = offsets[dvr_choice]
    try:
        preview_offset = timedelta(seconds=int(info.get("offset_seconds", 0)))
        col_p1, col_p2, col_p3 = st.columns(3)
        col_p1.metric("Saved Offset", format_timedelta(preview_offset))
        col_p2.write(f"**Actual sample:** {info.get('actual_sample', '-')}")
        col_p3.write(f"**CCTV sample:** {info.get('cctv_sample', '-')}")
        st.caption(f"Saved at: {info.get('stored_at', '-')}")
    except Exception:
        st.write(info)

    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button("✅ Apply saved offset", key="apply_saved"):
            st.session_state["applied_offset_seconds"] = int(info.get("offset_seconds", 0))
            st.success(f"Applied offset: {format_timedelta(timedelta(seconds=st.session_state['applied_offset_seconds']))}")

    with btn_col2:
        if st.button("🗑️ Delete this DVR", key="delete_dvr"):
            offsets = load_offsets()
            offsets.pop(dvr_choice, None)
            save_offsets(offsets)
            st.success(f"Deleted '{dvr_choice}'.")
            st.rerun()

# Clear applied offset
if st.session_state["applied_offset_seconds"] is not None:
    applied_td = timedelta(seconds=st.session_state["applied_offset_seconds"])
    st.info(f"🔒 A saved offset is active: **{format_timedelta(applied_td)}**")
    if st.button("❌ Clear applied offset", key="clear_offset"):
        st.session_state["applied_offset_seconds"] = None
        st.rerun()

st.markdown("---")


# ── Section 1: Reference times & offset calculation ─────────────────────────

st.subheader("1) Reference Times — Calculate Offset")
st.caption("Enter a known moment where you observed both the real clock and the DVR clock simultaneously.")

now = datetime.now()

colA, colB = st.columns(2)
with colA:
    ref_actual_date = st.date_input("Actual date", value=date.today(), key="ref_actual_date")
    ref_actual_time = time_selector("Actual time", "ref_act", time(now.hour, now.minute))

with colB:
    ref_cctv_date = st.date_input("CCTV date", value=date.today(), key="ref_cctv_date")
    ref_cctv_time = time_selector("CCTV time", "ref_cctv", time(now.hour, now.minute))

try:
    ref_actual_dt = datetime.combine(ref_actual_date, ref_actual_time)
    ref_cctv_dt = datetime.combine(ref_cctv_date, ref_cctv_time)
    computed_offset = ref_actual_dt - ref_cctv_dt
except Exception:
    st.error("Invalid date/time inputs in Section 1.")
    computed_offset = timedelta(0)


# ── Manual offset override ──────────────────────────────────────────────────

st.markdown("**Or enter a manual offset instead:**")
man_c1, man_c2 = st.columns(2)
with man_c1:
    manual_hours = st.number_input("Hours", value=0.0, step=0.5,
                                   help="Positive = CCTV behind real time; negative = CCTV ahead")
with man_c2:
    manual_minutes = st.number_input("Minutes", value=0, step=1)

manual_offset_active = (manual_hours != 0.0 or manual_minutes != 0)
manual_offset = timedelta(hours=manual_hours, minutes=manual_minutes)


# ── Determine effective offset (priority: saved > manual > computed) ─────────

if st.session_state["applied_offset_seconds"] is not None:
    effective_offset = timedelta(seconds=st.session_state["applied_offset_seconds"])
    offset_source = "saved DVR"
elif manual_offset_active:
    effective_offset = manual_offset
    offset_source = "manual entry"
else:
    effective_offset = computed_offset
    offset_source = "computed from reference times"

# Display offset summary
oc1, oc2 = st.columns(2)
with oc1:
    st.metric("Computed offset (Actual − CCTV)", format_timedelta(computed_offset))
with oc2:
    st.metric(f"Effective offset ({offset_source})", format_timedelta(effective_offset))

secs = effective_offset.total_seconds()
if secs > 0:
    st.write("📌 CCTV clock is **behind** real time — add the offset to get actual time from CCTV time.")
elif secs < 0:
    st.write("📌 CCTV clock is **ahead** of real time — subtract the absolute offset.")
else:
    st.write("📌 Clocks are exactly in sync.")


# ── Save current offset as a DVR entry ──────────────────────────────────────

st.markdown("**Save this offset under a DVR name:**")
new_dvr_name = st.text_input("DVR name (e.g. 'Shop Front DVR', 'DVR-3 Parking')", key="new_dvr_name")
if st.button("💾 Save offset", key="save_offset"):
    if not new_dvr_name.strip():
        st.warning("Please enter a DVR name before saving.")
    else:
        offsets = load_offsets()
        offsets[new_dvr_name.strip()] = {
            "offset_seconds": int(effective_offset.total_seconds()),
            "stored_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "actual_sample": format_dt(ref_actual_dt),
            "cctv_sample": format_dt(ref_cctv_dt),
        }
        save_offsets(offsets)
        st.success(f"Saved offset for '{new_dvr_name.strip()}'.")
        st.rerun()


# ── Section 2: Incident time conversions ────────────────────────────────────

st.markdown("---")
st.subheader("2) Convert Incident Times")

tab1, tab2 = st.tabs([
    "📍 Real Time → CCTV Time",
    "📼 CCTV Time → Real Time",
])

with tab1:
    st.info("**Scenario:** You know the true time the event occurred. Find where to scrub in the footage.")
    inc_c1, inc_c2 = st.columns(2)
    with inc_c1:
        incident_date = st.date_input("Real incident date", value=date.today(), key="incident_date")
    with inc_c2:
        incident_time = time_selector("Real incident time", "inc", time(0, 0))

    if st.button("🔍 Calculate CCTV timestamp", key="calc_cctv"):
        try:
            incident_dt = datetime.combine(incident_date, incident_time)
            cctv_inc = incident_dt - effective_offset
            st.success("Seek to this time on the DVR footage:")
            st.code(format_dt(cctv_inc), language=None)
            st.caption(f"Offset used: {format_timedelta(effective_offset)}  |  Source: {offset_source}")
        except Exception:
            st.error("Failed to convert. Check your inputs.")

with tab2:
    st.info("**Scenario:** You see an event on the footage at a displayed timestamp. Find the real-world time.")
    cctv_c1, cctv_c2 = st.columns(2)
    with cctv_c1:
        cctv_incident_date = st.date_input("CCTV date shown on footage", value=date.today(), key="cctv_incident_date")
    with cctv_c2:
        cctv_incident_time = time_selector("CCTV time shown on footage", "cctv_inc_time", time(0, 0))

    if st.button("🔍 Calculate real time", key="calc_real"):
        try:
            cctv_incident_dt = datetime.combine(cctv_incident_date, cctv_incident_time)
            actual_inc = cctv_incident_dt + effective_offset
            st.success("Actual real-world time of the incident:")
            st.code(format_dt(actual_inc), language=None)
            st.caption(f"Offset used: {format_timedelta(effective_offset)}  |  Source: {offset_source}")
        except Exception:
            st.error("Failed to convert. Check your inputs.")


# ── Footer ───────────────────────────────────────────────────────────────────

st.markdown("---")
st.caption(
    "Offsets are saved in 'dvr_offsets.json' alongside this script. "
    "All times are naive (no timezone conversions). "
    "Precision is at the minute level."
)
st.markdown(
    '<div style="text-align: center;">🏗️ Built & maintained by <strong>Amardeep Singh ITO</strong></div>',
    unsafe_allow_html=True,
)
