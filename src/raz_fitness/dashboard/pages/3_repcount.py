"""RepCount workouts — strength training log and volume trends."""

import plotly.graph_objects as go
import streamlit as st

from raz_fitness.dashboard.queries import (
    get_repcount_exercises,
    get_repcount_volume_by_date,
    get_repcount_workouts,
)

st.header("RepCount Workouts")

workouts = get_repcount_workouts()

if workouts.empty:
    st.info("No workout data yet. Drop a RepCount CSV export into `data/repcount/` and run a sync.")
else:
    exercises = get_repcount_exercises()

    # Workout summary
    unique_dates = workouts["date"].nunique()
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Workout Days", unique_dates)
    with col2:
        st.metric("Exercises", len(exercises))
    with col3:
        total_vol = workouts["volume"].sum()
        st.metric("Total Volume", f"{total_vol:,.0f} lbs" if total_vol else "N/A")

    # Exercise filter
    selected_exercises = st.multiselect(
        "Filter by exercise",
        exercises,
        default=None,
        placeholder="All exercises",
    )

    filtered = workouts
    if selected_exercises:
        filtered = workouts[workouts["exercise_name"].isin(selected_exercises)]

    # Volume over time chart
    st.subheader("Volume Over Time")
    volume_data = get_repcount_volume_by_date()
    if selected_exercises:
        volume_data = volume_data[volume_data["exercise_name"].isin(selected_exercises)]

    if not volume_data.empty:
        fig_vol = go.Figure()
        for exercise in volume_data["exercise_name"].unique():
            ex_data = volume_data[volume_data["exercise_name"] == exercise]
            fig_vol.add_trace(go.Scatter(
                x=ex_data["date"], y=ex_data["total_volume"],
                name=exercise, mode="lines+markers",
            ))
        fig_vol.update_layout(yaxis_title="Volume (lbs)", hovermode="x unified")
        st.plotly_chart(fig_vol, use_container_width=True)

    # Max weight progression
    st.subheader("Max Weight Progression")
    if not volume_data.empty:
        fig_max = go.Figure()
        for exercise in volume_data["exercise_name"].unique():
            ex_data = volume_data[volume_data["exercise_name"] == exercise]
            fig_max.add_trace(go.Scatter(
                x=ex_data["date"], y=ex_data["max_weight"],
                name=exercise, mode="lines+markers",
            ))
        fig_max.update_layout(yaxis_title="Weight (lbs)", hovermode="x unified")
        st.plotly_chart(fig_max, use_container_width=True)

    # Workout log table
    st.subheader("Workout Log")
    display = filtered[["date", "exercise_name", "set_number", "reps", "weight",
                         "volume", "notes"]].copy()
    display.columns = ["Date", "Exercise", "Set", "Reps", "Weight (lbs)",
                        "Volume", "Notes"]
    st.dataframe(display, use_container_width=True, hide_index=True)
