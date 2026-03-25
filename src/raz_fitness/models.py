"""SQLAlchemy models for all health data sources."""

from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class OuraSleep(Base):
    __tablename__ = "oura_sleep"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, unique=True)
    total_sleep_duration: Mapped[int | None] = mapped_column(Integer)  # seconds
    rem_sleep_duration: Mapped[int | None] = mapped_column(Integer)
    deep_sleep_duration: Mapped[int | None] = mapped_column(Integer)
    light_sleep_duration: Mapped[int | None] = mapped_column(Integer)
    awake_time: Mapped[int | None] = mapped_column(Integer)
    efficiency: Mapped[int | None] = mapped_column(Integer)  # percentage
    hr_lowest: Mapped[int | None] = mapped_column(Integer)
    hr_average: Mapped[float | None] = mapped_column(Float)
    hrv_average: Mapped[int | None] = mapped_column(Integer)
    breath_average: Mapped[float | None] = mapped_column(Float)
    temperature_deviation: Mapped[float | None] = mapped_column(Float)
    restless_periods: Mapped[int | None] = mapped_column(Integer)
    bedtime_start: Mapped[str | None] = mapped_column(String)
    bedtime_end: Mapped[str | None] = mapped_column(String)
    raw_json: Mapped[str | None] = mapped_column(Text)  # store full API response


class OuraActivity(Base):
    __tablename__ = "oura_activity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, unique=True)
    score: Mapped[int | None] = mapped_column(Integer)
    steps: Mapped[int | None] = mapped_column(Integer)
    active_calories: Mapped[int | None] = mapped_column(Integer)
    total_calories: Mapped[int | None] = mapped_column(Integer)
    sedentary_time: Mapped[int | None] = mapped_column(Integer)  # seconds
    high_activity_time: Mapped[int | None] = mapped_column(Integer)
    medium_activity_time: Mapped[int | None] = mapped_column(Integer)
    low_activity_time: Mapped[int | None] = mapped_column(Integer)
    equivalent_walking_distance: Mapped[int | None] = mapped_column(Integer)  # meters
    raw_json: Mapped[str | None] = mapped_column(Text)


class OuraReadiness(Base):
    __tablename__ = "oura_readiness"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, unique=True)
    score: Mapped[int | None] = mapped_column(Integer)
    temperature_deviation: Mapped[float | None] = mapped_column(Float)
    temperature_trend_deviation: Mapped[float | None] = mapped_column(Float)
    activity_balance: Mapped[int | None] = mapped_column(Integer)
    body_temperature: Mapped[int | None] = mapped_column(Integer)
    hrv_balance: Mapped[int | None] = mapped_column(Integer)
    previous_day_activity: Mapped[int | None] = mapped_column(Integer)
    previous_night: Mapped[int | None] = mapped_column(Integer)
    recovery_index: Mapped[int | None] = mapped_column(Integer)
    resting_heart_rate: Mapped[int | None] = mapped_column(Integer)
    sleep_balance: Mapped[int | None] = mapped_column(Integer)
    raw_json: Mapped[str | None] = mapped_column(Text)


class GarminActivity(Base):
    __tablename__ = "garmin_activity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activity_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    activity_type: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str | None] = mapped_column(String)
    distance: Mapped[float | None] = mapped_column(Float)  # meters
    duration: Mapped[float | None] = mapped_column(Float)  # seconds
    avg_pace: Mapped[float | None] = mapped_column(Float)  # min/km
    avg_hr: Mapped[int | None] = mapped_column(Integer)
    max_hr: Mapped[int | None] = mapped_column(Integer)
    calories: Mapped[int | None] = mapped_column(Integer)
    elevation_gain: Mapped[float | None] = mapped_column(Float)  # meters
    avg_cadence: Mapped[float | None] = mapped_column(Float)
    vo2_max: Mapped[float | None] = mapped_column(Float)
    raw_json: Mapped[str | None] = mapped_column(Text)


class RepCountWorkout(Base):
    __tablename__ = "repcount_workout"
    __table_args__ = (
        UniqueConstraint("date", "exercise_name", "set_number", name="uq_repcount_set"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    exercise_name: Mapped[str] = mapped_column(String, nullable=False)
    set_number: Mapped[int] = mapped_column(Integer, nullable=False)
    reps: Mapped[int | None] = mapped_column(Integer)
    weight: Mapped[float | None] = mapped_column(Float)  # lbs or kg
    duration: Mapped[float | None] = mapped_column(Float)  # seconds, for timed sets
    volume: Mapped[float | None] = mapped_column(Float)  # reps * weight
    notes: Mapped[str | None] = mapped_column(String)


class FunctionHealthBiomarker(Base):
    __tablename__ = "function_health_biomarker"
    __table_args__ = (
        UniqueConstraint("test_date", "biomarker_name", name="uq_biomarker_result"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    biomarker_name: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String)
    reference_range_low: Mapped[float | None] = mapped_column(Float)
    reference_range_high: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str | None] = mapped_column(String)  # optimal, normal, out_of_range
    category: Mapped[str | None] = mapped_column(String)  # e.g. cardiovascular, metabolic
    raw_json: Mapped[str | None] = mapped_column(Text)


class SyncLog(Base):
    __tablename__ = "sync_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String, nullable=False)
    sync_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)  # success, error
    records_fetched: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
