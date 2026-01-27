"""
Streamlit app: Multi-DVR CCTV <-> Actual Time Converter

Features:
- Enter a known pair: Actual time (today) and CCTV time (today) to compute offset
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

OFFSETS_FILE = "dvr_offsets.json"

st.set_page_config(page_title="CCTV Time Converter", layout="wide")
st.title("📼 CCTV ↔ Time Checker by Amardeep ITO")


# Helper functions

def format_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_timedelta(td: timedelta) -> str:
    total = int(td.total_seconds())
    sign = "-" if total < 0 else ""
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
    Custom time selector using dropdowns (selectboxes) for Hour and Minute.
    This avoids the mobile keyboard popup and allows minute-level precision.
    """
    st.write(label)
    c1, c2 = st.columns(2)
    
    # Hours: 00 to 23
    hours = [f"{h:02d}" for h in range(24)]
    # Minutes: 00 to 59
    minutes = [f"{m:02d}" for m in range(60)]
    
    with c1:
        h_sel = st.selectbox(
            "Hour", 
            hours, 
            index=default_val.hour, 
            key=f"{key_prefix}_hour"
        )
    with c2:
        m_sel = st.selectbox(
            "Minute", 
            minutes, 
            index=default_val.minute, 
            key=f"{key_prefix}_minute"
        )
        
    return time(int(h_sel), int(m_sel))


def load_offsets():
    if not os.path.exists(OFFSETS_FILE):
        return {}
    try:
        with open(OFFSETS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_offsets(obj):
    with open(OFFSETS_FILE, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


# --- DVR selection / saved offsets ---
offsets = load_offsets()

if offsets:
    dvr_choice = st.selectbox("Load saved DVR", ["-- none --"] + list(offsets.keys()))
else:
    dvr_choice = "-- none --"

if dvr_choice and dvr_choice != "-- none --":
    st.write("**Saved offset details:**")
    info = offsets[dvr_choice]
    try:
        preview_offset = timedelta(seconds=int(info.get("offset_seconds", 0)))
        st.write(f"Saved offset: {format_timedelta(preview_offset)}")
        st.write(f"Saved at: {info.get('stored_at','-')}")
        st.write(f"Sample Actual: {info.get('actual_sample','-')}")
        st.write(f"Sample CCTV: {info.get('cctv_sample','-')}")
    except Exception:
        st.write(info)

# Option to apply saved offset directly
use_saved = False
saved_offset = None
if dvr_choice and dvr_choice != "-- none --":
    if st.button("Apply saved offset for conversions"):
        try:
            saved_offset = timedelta(seconds=int(offsets[dvr_choice]["offset_seconds"]))
            use_saved = True
            st.success(f"Applied saved offset: {format_timedelta(saved_offset)}")
            # expose in session for use below
            st.session_state["applied_offset_seconds"] = offsets[dvr_choice]["offset_seconds"]
        except Exception:
            st.error("Could not apply saved offset (corrupt data).")

# --- Reference times (first two fields user requested) ---
st.markdown("---")
st.subheader("1) Reference times (calculate offset)")
colA, colB = st.columns(2)
# default values: today and now
now = datetime.now()

def default_time_now_round_min():
    return time(now.hour, now.minute)

with colA:
    ref_actual_date = st.date_input("Actual date (any date)", value=st.session_state.get('ref_actual_date', date.today()), key='ref_actual_date')
    # ref_actual_time = st.time_input("Actual time (any time)", value=st.session_state.get('ref_actual_time', default_time_now_round_min()), key='ref_actual_time')
    ref_actual_time = time_selector("Actual time", "ref_act", st.session_state.get('ref_actual_time', default_time_now_round_min()))

with colB:
    ref_cctv_date = st.date_input("CCTV date (any date)", value=st.session_state.get('ref_cctv_date', date.today()), key='ref_cctv_date')
    # ref_cctv_time = st.time_input("CCTV time (any time)", value=st.session_state.get('ref_cctv_time', default_time_now_round_min()), key='ref_cctv_time')
    ref_cctv_time = time_selector("CCTV time", "ref_cctv", st.session_state.get('ref_cctv_time', default_time_now_round_min()))

# Build datetimes
try:
    ref_actual_dt = datetime.combine(ref_actual_date, ref_actual_time)
    ref_cctv_dt = datetime.combine(ref_cctv_date, ref_cctv_time)
except Exception as e:
    st.error("Invalid date/time inputs.")
    st.stop()

# If a saved offset was applied, show it; otherwise compute from inputs
if "applied_offset_seconds" in st.session_state and st.session_state["applied_offset_seconds"] is not None:
    offset = timedelta(seconds=int(st.session_state["applied_offset_seconds"]))
    st.info("Using applied saved offset for conversions (you can still update reference times if needed).")
else:
    offset = ref_actual_dt - ref_cctv_dt

computed_offset = offset  # Keep original for display

st.write("**Computed offset (Actual - CCTV):**", format_timedelta(offset))
if offset.total_seconds() > 0:
    st.write("Interpretation: CCTV clock is **behind** the real/actual clock by the amount above.")
elif offset.total_seconds() < 0:
    st.write("Interpretation: CCTV clock is **ahead** of the real/actual clock by the absolute amount above.")
else:
    st.write("Interpretation: clocks are exactly synchronized.")

# Manual offset override
st.markdown("**Or enter manual offset:**")
man_col1, man_col2 = st.columns(2)
manual_hours = st.number_input("Hours", value=0.0, step=0.5, help="Positive if CCTV behind, negative if ahead")
manual_minutes = st.number_input("Minutes", value=0, step=1)
if manual_hours != 0.0 or manual_minutes != 0:
    manual_offset = timedelta(hours=manual_hours, minutes=manual_minutes)
    offset = manual_offset
    st.info(f"**Using manual offset:** {format_timedelta(offset)}")

# Buttons to save the current offset under DVR name


# Option to delete a saved DVR
if dvr_choice and dvr_choice != "-- none --":
    if st.button("Delete selected DVR offset"):
        offsets = load_offsets()
        if dvr_choice in offsets:
            offsets.pop(dvr_choice)
            save_offsets(offsets)
            st.success(f"Deleted '{dvr_choice}' from saved offsets.")

# --- Incident conversion (third field user requested) ---
st.markdown("---")
st.subheader("2) Actual Incident Time → CCTV Timestamp to Check")
inc_col1, inc_col2 = st.columns(2)
with inc_col1:
    incident_date = st.date_input("Incident date (any date)", value=st.session_state.get('incident_date', date.today()), key='incident_date')
with inc_col2:
    # incident_time = st.time_input("Incident time (HH:MM) (any time)", value=st.session_state.get('incident_time', time(0, 0)), key='incident_time')
    incident_time = time_selector("Incident time", "inc", st.session_state.get('incident_time', time(0, 0)))

if st.button("Calculate CCTV Time"):
    try:
        incident_dt = datetime.combine(incident_date, incident_time)
        if incident_date > date.today():
            st.warning("Incident date is in the future—double-check.")
        elif incident_date < date.today() - timedelta(days=365*5):  # Arbitrary 5-year limit
            st.warning("Incident date is very old—confirm accuracy.")
        cctv_inc = incident_dt - offset
        st.success("CCTV recording time (what the CCTV clock will show):")
        st.code(format_dt(cctv_inc))
        st.write("(Select and copy the timestamp above to check on DVR footage.)")
        st.write(f"Offset used: {format_timedelta(offset)}")
    except Exception as e:
        st.error("Failed to convert incident time. Check inputs.")

st.write("---")
st.caption("Offsets are saved locally in 'dvr_offsets.json' next to this script. Times are naive (no timezone conversions). If you want timezone-aware behavior or batch CSV import/export, I can add it.")
st.markdown('<div style="text-align: center;">🏗️ Build and ‍💻 Maintained by <strong>Amardeep Singh ITO</strong></div>', unsafe_allow_html=True)
