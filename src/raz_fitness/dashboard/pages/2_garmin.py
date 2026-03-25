"""Garmin Connect trends — running performance over time."""

import plotly.graph_objects as go
import streamlit as st

from raz_fitness.dashboard.queries import get_garmin_runs

st.header("Garmin Runs")

runs = get_garmin_runs()

if runs.empty:
    st.info("No running data yet. Run a sync to populate data.")
else:
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Runs", len(runs))
    with col2:
        st.metric("Total Distance", f"{runs['distance_km'].sum():.1f} km")
    with col3:
        st.metric("Avg Pace", f"{runs['avg_pace'].mean():.2f} min/km")
    with col4:
        avg_hr = runs["avg_hr"].mean()
        st.metric("Avg Heart Rate", f"{avg_hr:.0f} bpm" if avg_hr else "N/A")

    # Distance over time
    st.subheader("Distance per Run")
    fig_dist = go.Figure()
    fig_dist.add_trace(go.Bar(
        x=runs["date"], y=runs["distance_km"],
        name="Distance", marker_color="#2ecc71",
        text=runs["name"],
        hovertemplate="%{text}<br>%{y:.1f} km<extra></extra>",
    ))
    fig_dist.update_layout(yaxis_title="km")
    st.plotly_chart(fig_dist, use_container_width=True)

    col1, col2 = st.columns(2)

    with col1:
        # Pace trend
        st.subheader("Average Pace")
        fig_pace = go.Figure()
        fig_pace.add_trace(go.Scatter(
            x=runs["date"], y=runs["avg_pace"],
            name="Avg Pace", mode="lines+markers",
            line={"color": "#e67e22"},
        ))
        fig_pace.update_layout(
            yaxis_title="min/km",
            yaxis_autorange="reversed",  # Lower pace = faster = better at top
        )
        st.plotly_chart(fig_pace, use_container_width=True)

    with col2:
        # Heart rate trend
        st.subheader("Heart Rate")
        fig_hr = go.Figure()
        fig_hr.add_trace(go.Scatter(
            x=runs["date"], y=runs["avg_hr"],
            name="Avg HR", mode="lines+markers",
            line={"color": "#e74c3c"},
        ))
        fig_hr.add_trace(go.Scatter(
            x=runs["date"], y=runs["max_hr"],
            name="Max HR", mode="lines+markers",
            line={"color": "#c0392b", "dash": "dot"},
        ))
        fig_hr.update_layout(yaxis_title="BPM", hovermode="x unified")
        st.plotly_chart(fig_hr, use_container_width=True)

    col1, col2 = st.columns(2)

    with col1:
        # Duration trend
        st.subheader("Duration")
        fig_dur = go.Figure()
        fig_dur.add_trace(go.Bar(
            x=runs["date"], y=runs["duration_min"],
            name="Duration", marker_color="#3498db",
        ))
        fig_dur.update_layout(yaxis_title="Minutes")
        st.plotly_chart(fig_dur, use_container_width=True)

    with col2:
        # Elevation gain
        if runs["elevation_gain"].notna().any():
            st.subheader("Elevation Gain")
            fig_elev = go.Figure()
            fig_elev.add_trace(go.Bar(
                x=runs["date"], y=runs["elevation_gain"],
                name="Elevation", marker_color="#1abc9c",
            ))
            fig_elev.update_layout(yaxis_title="Meters")
            st.plotly_chart(fig_elev, use_container_width=True)

    # VO2 Max trend (if available)
    if runs["vo2_max"].notna().any():
        st.subheader("VO2 Max")
        vo2_data = runs.dropna(subset=["vo2_max"])
        fig_vo2 = go.Figure()
        fig_vo2.add_trace(go.Scatter(
            x=vo2_data["date"], y=vo2_data["vo2_max"],
            name="VO2 Max", mode="lines+markers",
            line={"color": "#9b59b6"},
        ))
        fig_vo2.update_layout(yaxis_title="mL/kg/min")
        st.plotly_chart(fig_vo2, use_container_width=True)

    # Run log table
    st.subheader("Run Log")
    display_cols = ["date", "name", "distance_km", "duration_min", "avg_pace",
                    "avg_hr", "max_hr", "calories", "elevation_gain"]
    display = runs[display_cols].copy()
    display.columns = ["Date", "Name", "Distance (km)", "Duration (min)", "Pace (min/km)",
                        "Avg HR", "Max HR", "Calories", "Elevation (m)"]
    st.dataframe(display, use_container_width=True, hide_index=True)
