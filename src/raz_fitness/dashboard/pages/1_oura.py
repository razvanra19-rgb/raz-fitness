"""Oura Ring trends — sleep, activity, and readiness."""

import plotly.graph_objects as go
import streamlit as st

from raz_fitness.dashboard.queries import get_oura_activity, get_oura_readiness, get_oura_sleep

st.header("Oura Ring")

tab_sleep, tab_activity, tab_readiness = st.tabs(["Sleep", "Activity", "Readiness"])

# --- Sleep ---
with tab_sleep:
    sleep = get_oura_sleep()
    if sleep.empty:
        st.info("No sleep data yet. Run a sync to populate data.")
    else:
        st.subheader("Sleep Duration")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=sleep["date"], y=sleep["total_sleep_duration_hrs"],
            name="Total Sleep", mode="lines+markers",
        ))
        fig.add_trace(go.Scatter(
            x=sleep["date"], y=sleep["deep_sleep_duration_hrs"],
            name="Deep Sleep", mode="lines+markers",
        ))
        fig.add_trace(go.Scatter(
            x=sleep["date"], y=sleep["rem_sleep_duration_hrs"],
            name="REM Sleep", mode="lines+markers",
        ))
        fig.add_trace(go.Scatter(
            x=sleep["date"], y=sleep["light_sleep_duration_hrs"],
            name="Light Sleep", mode="lines+markers",
        ))
        fig.update_layout(yaxis_title="Hours", hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Sleep Efficiency")
            fig_eff = go.Figure()
            fig_eff.add_trace(go.Scatter(
                x=sleep["date"], y=sleep["efficiency"],
                name="Efficiency %", mode="lines+markers",
                line={"color": "#2ecc71"},
            ))
            fig_eff.update_layout(yaxis_title="%", yaxis_range=[0, 100])
            st.plotly_chart(fig_eff, use_container_width=True)

        with col2:
            st.subheader("Heart Rate & HRV")
            fig_hr = go.Figure()
            fig_hr.add_trace(go.Scatter(
                x=sleep["date"], y=sleep["hr_lowest"],
                name="Lowest HR", mode="lines+markers",
                line={"color": "#e74c3c"},
            ))
            fig_hr.add_trace(go.Scatter(
                x=sleep["date"], y=sleep["hrv_average"],
                name="Avg HRV", mode="lines+markers",
                line={"color": "#3498db"},
                yaxis="y2",
            ))
            fig_hr.update_layout(
                yaxis_title="BPM",
                yaxis2={"title": "HRV (ms)", "overlaying": "y", "side": "right"},
                hovermode="x unified",
            )
            st.plotly_chart(fig_hr, use_container_width=True)

        st.subheader("Temperature Deviation")
        fig_temp = go.Figure()
        fig_temp.add_trace(go.Bar(
            x=sleep["date"], y=sleep["temperature_deviation"],
            name="Temp Deviation",
            marker_color=sleep["temperature_deviation"].apply(
                lambda v: "#e74c3c" if v and v > 0 else "#3498db"
            ),
        ))
        fig_temp.update_layout(yaxis_title="Deviation (\u00b0C)")
        st.plotly_chart(fig_temp, use_container_width=True)

# --- Activity ---
with tab_activity:
    activity = get_oura_activity()
    if activity.empty:
        st.info("No activity data yet. Run a sync to populate data.")
    else:
        st.subheader("Daily Steps")
        fig_steps = go.Figure()
        fig_steps.add_trace(go.Bar(
            x=activity["date"], y=activity["steps"],
            name="Steps", marker_color="#2ecc71",
        ))
        fig_steps.update_layout(yaxis_title="Steps")
        st.plotly_chart(fig_steps, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Calories")
            fig_cal = go.Figure()
            fig_cal.add_trace(go.Scatter(
                x=activity["date"], y=activity["total_calories"],
                name="Total", mode="lines+markers",
            ))
            fig_cal.add_trace(go.Scatter(
                x=activity["date"], y=activity["active_calories"],
                name="Active", mode="lines+markers",
            ))
            fig_cal.update_layout(yaxis_title="kcal", hovermode="x unified")
            st.plotly_chart(fig_cal, use_container_width=True)

        with col2:
            st.subheader("Activity Score")
            fig_score = go.Figure()
            fig_score.add_trace(go.Scatter(
                x=activity["date"], y=activity["score"],
                name="Score", mode="lines+markers",
                line={"color": "#9b59b6"},
            ))
            fig_score.update_layout(yaxis_title="Score", yaxis_range=[0, 100])
            st.plotly_chart(fig_score, use_container_width=True)

# --- Readiness ---
with tab_readiness:
    readiness = get_oura_readiness()
    if readiness.empty:
        st.info("No readiness data yet. Run a sync to populate data.")
    else:
        st.subheader("Readiness Score")
        fig_ready = go.Figure()
        fig_ready.add_trace(go.Scatter(
            x=readiness["date"], y=readiness["score"],
            name="Readiness", mode="lines+markers",
            line={"color": "#e67e22"},
        ))
        fig_ready.update_layout(yaxis_title="Score", yaxis_range=[0, 100])
        st.plotly_chart(fig_ready, use_container_width=True)

        st.subheader("Contributing Factors")
        contributors = ["activity_balance", "hrv_balance", "recovery_index",
                         "resting_heart_rate", "sleep_balance"]
        fig_contrib = go.Figure()
        for col in contributors:
            if col in readiness.columns:
                fig_contrib.add_trace(go.Scatter(
                    x=readiness["date"], y=readiness[col],
                    name=col.replace("_", " ").title(),
                    mode="lines+markers",
                ))
        fig_contrib.update_layout(yaxis_title="Score", hovermode="x unified")
        st.plotly_chart(fig_contrib, use_container_width=True)
