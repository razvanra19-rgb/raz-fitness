"""Data access layer for the Streamlit dashboard.

Provides functions that query the SQLite database and return pandas DataFrames
for visualization.
"""

import pandas as pd
from sqlalchemy import create_engine, text

from raz_fitness.config import get_settings


def get_engine(database_url: str | None = None):
    url = database_url or get_settings().database_url
    return create_engine(url, echo=False)


def query_df(sql: str, database_url: str | None = None) -> pd.DataFrame:
    """Run a SQL query and return results as a DataFrame."""
    engine = get_engine(database_url)
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


# --- Oura queries ---

def get_oura_sleep(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT date, total_sleep_duration, rem_sleep_duration, deep_sleep_duration, "
        "light_sleep_duration, awake_time, efficiency, hr_lowest, hr_average, "
        "hrv_average, breath_average, temperature_deviation "
        "FROM oura_sleep ORDER BY date",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        # Convert seconds to hours for readability
        for col in [
            "total_sleep_duration", "rem_sleep_duration",
            "deep_sleep_duration", "light_sleep_duration", "awake_time",
        ]:
            if col in df.columns:
                df[f"{col}_hrs"] = df[col] / 3600
    return df


def get_oura_activity(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT date, score, steps, active_calories, total_calories, "
        "sedentary_time, high_activity_time, medium_activity_time, low_activity_time "
        "FROM oura_activity ORDER BY date",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def get_oura_readiness(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT date, score, temperature_deviation, temperature_trend_deviation, "
        "activity_balance, hrv_balance, recovery_index, resting_heart_rate, sleep_balance "
        "FROM oura_readiness ORDER BY date",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


# --- Garmin queries ---

def get_garmin_runs(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT date, name, distance, duration, avg_pace, avg_hr, max_hr, "
        "calories, elevation_gain, avg_cadence, vo2_max "
        "FROM garmin_activity ORDER BY date",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        if "distance" in df.columns:
            df["distance_km"] = df["distance"] / 1000
        if "duration" in df.columns:
            df["duration_min"] = df["duration"] / 60
    return df


# --- RepCount queries ---

def get_repcount_workouts(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT date, exercise_name, set_number, reps, weight, duration, volume, notes "
        "FROM repcount_workout ORDER BY date DESC, exercise_name, set_number",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def get_repcount_exercises(database_url: str | None = None) -> list[str]:
    """Get a list of all unique exercise names."""
    df = query_df(
        "SELECT DISTINCT exercise_name FROM repcount_workout ORDER BY exercise_name",
        database_url,
    )
    return df["exercise_name"].tolist() if not df.empty else []


def get_repcount_volume_by_date(database_url: str | None = None) -> pd.DataFrame:
    """Get total volume per exercise per day."""
    df = query_df(
        "SELECT date, exercise_name, SUM(volume) as total_volume, COUNT(*) as sets, "
        "MAX(weight) as max_weight "
        "FROM repcount_workout "
        "GROUP BY date, exercise_name ORDER BY date",
        database_url,
    )
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


# --- Function Health queries ---

def get_biomarkers(database_url: str | None = None) -> pd.DataFrame:
    df = query_df(
        "SELECT test_date, biomarker_name, value, unit, reference_range_low, "
        "reference_range_high, status, category "
        "FROM function_health_biomarker ORDER BY biomarker_name, test_date",
        database_url,
    )
    if not df.empty:
        df["test_date"] = pd.to_datetime(df["test_date"])
    return df


def get_biomarker_categories(database_url: str | None = None) -> list[str]:
    """Get unique biomarker categories."""
    df = query_df(
        "SELECT DISTINCT category FROM function_health_biomarker "
        "WHERE category IS NOT NULL ORDER BY category",
        database_url,
    )
    return df["category"].tolist() if not df.empty else []
