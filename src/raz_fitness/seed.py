"""Seed the database with realistic sample data for development and demo purposes.

Usage:
    python -m raz_fitness.seed          # Seed with 30 days of data
    python -m raz_fitness.seed --days 90  # Seed with 90 days of data
    python -m raz_fitness.seed --clear  # Clear existing data first
"""

import argparse
import random
from datetime import date, timedelta

from sqlalchemy.orm import Session

from raz_fitness.config import get_settings
from raz_fitness.db import get_session_factory, init_db, upsert_record
from raz_fitness.models import (
    FunctionHealthBiomarker,
    GarminActivity,
    OuraActivity,
    OuraReadiness,
    OuraSleep,
    RepCountWorkout,
)


def seed_oura_sleep(session: Session, days: int, end_date: date) -> int:
    """Generate realistic sleep data with natural variation."""
    count = 0
    for i in range(days):
        d = end_date - timedelta(days=i)
        # Base sleep ~7.5 hours with weekly rhythm (less on weekdays)
        is_weekend = d.weekday() >= 5
        base_sleep = 8.0 if is_weekend else 7.2
        noise = random.gauss(0, 0.4)
        total_hrs = max(5.0, min(10.0, base_sleep + noise))
        total_secs = int(total_hrs * 3600)

        # Sleep stages as proportions
        deep_pct = random.uniform(0.12, 0.22)
        rem_pct = random.uniform(0.18, 0.25)
        awake_pct = random.uniform(0.02, 0.08)
        light_pct = 1.0 - deep_pct - rem_pct - awake_pct

        # HR and HRV with slight downward trend in resting HR (fitness improving)
        trend = i / days  # 0 = most recent, 1 = oldest
        hr_lowest = int(46 + trend * 6 + random.gauss(0, 2))
        hrv_avg = int(48 - trend * 8 + random.gauss(0, 5))
        efficiency = int(min(99, max(60, 88 + random.gauss(0, 4))))

        upsert_record(session, OuraSleep, {"date": d}, {
            "total_sleep_duration": total_secs,
            "rem_sleep_duration": int(total_secs * rem_pct),
            "deep_sleep_duration": int(total_secs * deep_pct),
            "light_sleep_duration": int(total_secs * light_pct),
            "awake_time": int(total_secs * awake_pct),
            "efficiency": efficiency,
            "hr_lowest": hr_lowest,
            "hr_average": hr_lowest + random.randint(5, 10),
            "hrv_average": max(15, hrv_avg),
            "breath_average": round(14.5 + random.gauss(0, 0.5), 1),
            "temperature_deviation": round(random.gauss(0, 0.3), 2),
            "restless_periods": random.randint(2, 15),
        })
        count += 1
    return count


def seed_oura_activity(session: Session, days: int, end_date: date) -> int:
    """Generate realistic daily activity data."""
    count = 0
    for i in range(days):
        d = end_date - timedelta(days=i)
        is_weekend = d.weekday() >= 5
        base_steps = 10000 if is_weekend else 7500
        steps = int(max(2000, base_steps + random.gauss(0, 2500)))

        upsert_record(session, OuraActivity, {"date": d}, {
            "score": int(min(100, max(30, 75 + random.gauss(0, 12)))),
            "steps": steps,
            "active_calories": int(steps * 0.04 + random.gauss(0, 50)),
            "total_calories": int(2100 + steps * 0.04 + random.gauss(0, 100)),
            "sedentary_time": int(max(3600, 28800 - steps * 0.8 + random.gauss(0, 3600))),
            "high_activity_time": int(max(0, random.gauss(1800, 900))),
            "medium_activity_time": int(max(0, random.gauss(3600, 1200))),
            "low_activity_time": int(max(0, random.gauss(7200, 2400))),
        })
        count += 1
    return count


def seed_oura_readiness(session: Session, days: int, end_date: date) -> int:
    """Generate realistic readiness scores."""
    count = 0
    for i in range(days):
        d = end_date - timedelta(days=i)
        base_score = 78 + random.gauss(0, 10)
        score = int(min(100, max(30, base_score)))

        upsert_record(session, OuraReadiness, {"date": d}, {
            "score": score,
            "temperature_deviation": round(random.gauss(0, 0.2), 2),
            "temperature_trend_deviation": round(random.gauss(0, 0.15), 2),
            "activity_balance": int(min(100, max(20, score + random.gauss(0, 8)))),
            "hrv_balance": int(min(100, max(20, score + random.gauss(0, 10)))),
            "recovery_index": int(min(100, max(20, score + random.gauss(5, 8)))),
            "resting_heart_rate": int(min(100, max(30, 75 + random.gauss(0, 10)))),
            "sleep_balance": int(min(100, max(20, score + random.gauss(0, 7)))),
        })
        count += 1
    return count


def seed_garmin_runs(session: Session, days: int, end_date: date) -> int:
    """Generate realistic running data (~3-4 runs per week."""
    count = 0
    run_days = set()
    # Schedule runs on Mon, Wed, Fri, Sat with some randomness
    for i in range(days):
        d = end_date - timedelta(days=i)
        if d.weekday() in (0, 2, 4, 5) and random.random() > 0.15:
            run_days.add(d)

    run_types = [
        ("Easy Run", 5.0, 6.0, 5.8),
        ("Tempo Run", 8.0, 10.0, 5.0),
        ("Long Run", 12.0, 18.0, 5.6),
        ("Interval Session", 6.0, 8.0, 4.8),
        ("Recovery Run", 4.0, 5.0, 6.2),
    ]

    for j, d in enumerate(sorted(run_days)):
        # Pick a run type, with long runs on Saturday
        if d.weekday() == 5:
            name, dist_low, dist_high, base_pace = run_types[2]  # Long run
        else:
            name, dist_low, dist_high, base_pace = random.choice(
                [run_types[0], run_types[1], run_types[3], run_types[4]]
            )

        distance_km = round(random.uniform(dist_low, dist_high), 2)
        # Fitness improvement: pace improves slightly over time
        trend = j / max(len(run_days), 1)
        pace = base_pace - trend * 0.3 + random.gauss(0, 0.15)
        duration_sec = distance_km * pace * 60
        avg_hr = int(145 + (pace - 5.5) * -10 + random.gauss(0, 5))

        upsert_record(session, GarminActivity, {"activity_id": f"seed_run_{j}"}, {
            "date": d,
            "activity_type": "running",
            "name": name,
            "distance": round(distance_km * 1000, 1),
            "duration": round(duration_sec, 1),
            "avg_pace": round(pace, 2),
            "avg_hr": min(195, max(120, avg_hr)),
            "max_hr": min(205, max(avg_hr + 10, avg_hr + random.randint(10, 25))),
            "calories": int(distance_km * 65 + random.gauss(0, 30)),
            "elevation_gain": round(distance_km * random.uniform(3, 12), 1),
            "avg_cadence": round(170 + random.gauss(0, 5), 1),
            "vo2_max": round(47.0 + trend * 3 + random.gauss(0, 0.5), 1),
        })
        count += 1
    return count


def seed_repcount_workouts(session: Session, days: int, end_date: date) -> int:
    """Generate realistic strength training data (~3 sessions per week."""
    count = 0

    # PPL split: Push (Mon), Pull (Wed), Legs (Fri)
    push_exercises = [
        ("Bench Press", 135, 185, 5, 8),
        ("Overhead Press", 85, 115, 5, 8),
        ("Incline Dumbbell Press", 50, 70, 4, 10),
        ("Lateral Raises", 15, 25, 3, 12),
        ("Tricep Pushdown", 40, 60, 3, 12),
    ]
    pull_exercises = [
        ("Barbell Row", 135, 185, 5, 8),
        ("Pull-ups", 0, 25, 4, 8),  # bodyweight + added weight
        ("Face Pulls", 25, 40, 3, 15),
        ("Dumbbell Curl", 25, 40, 3, 10),
        ("Hammer Curl", 25, 35, 3, 10),
    ]
    leg_exercises = [
        ("Squat", 185, 275, 5, 5),
        ("Romanian Deadlift", 135, 225, 4, 8),
        ("Leg Press", 270, 360, 4, 10),
        ("Leg Curl", 80, 120, 3, 12),
        ("Calf Raises", 135, 185, 4, 15),
    ]

    for i in range(days):
        d = end_date - timedelta(days=i)
        weekday = d.weekday()

        if weekday == 0:
            exercises = push_exercises
        elif weekday == 2:
            exercises = pull_exercises
        elif weekday == 4:
            exercises = leg_exercises
        else:
            continue

        # Skip ~10% of sessions randomly
        if random.random() < 0.1:
            continue

        # Progressive overload: weights increase slightly over time
        progress = i / days  # 0 = most recent, 1 = oldest
        for ex_name, weight_low, weight_high, num_sets, target_reps in exercises:
            # Weight progresses from low to high over time
            base_weight = weight_high - progress * (weight_high - weight_low)
            for s in range(1, num_sets + 1):
                # Last sets might have fewer reps
                rep_drop = max(0, s - 3)
                reps = max(1, target_reps - rep_drop + random.randint(-1, 1))
                weight = round(base_weight + random.gauss(0, 5), 0)
                weight = max(weight_low * 0.8, weight)

                upsert_record(
                    session, RepCountWorkout,
                    {"date": d, "exercise_name": ex_name, "set_number": s},
                    {
                        "reps": reps,
                        "weight": weight,
                        "volume": reps * weight,
                    },
                )
                count += 1
    return count


def seed_function_health(session: Session) -> int:
    """Generate two rounds of blood work (6 months apart)."""
    count = 0
    test_dates = [date(2025, 1, 15), date(2025, 7, 15)]

    biomarkers = [
        # (name, unit, ref_low, ref_high, category, base_values)
        ("LDL Cholesterol", "mg/dL", 0, 100, "cardiovascular", [98, 88]),
        ("HDL Cholesterol", "mg/dL", 40, 100, "cardiovascular", [52, 58]),
        ("Total Cholesterol", "mg/dL", 0, 200, "cardiovascular", [175, 168]),
        ("Triglycerides", "mg/dL", 0, 150, "cardiovascular", [85, 78]),
        ("Fasting Glucose", "mg/dL", 70, 100, "metabolic", [92, 88]),
        ("HbA1c", "%", 0, 5.7, "metabolic", [5.2, 5.1]),
        ("Insulin", "uIU/mL", 2.6, 24.9, "metabolic", [6.8, 5.9]),
        ("TSH", "mIU/L", 0.45, 4.5, "thyroid", [2.1, 1.9]),
        ("Free T4", "ng/dL", 0.82, 1.77, "thyroid", [1.2, 1.25]),
        ("Vitamin D", "ng/mL", 30, 100, "vitamins", [38, 52]),
        ("Vitamin B12", "pg/mL", 232, 1245, "vitamins", [480, 520]),
        ("Ferritin", "ng/mL", 30, 400, "iron", [95, 110]),
        ("Iron", "ug/dL", 38, 169, "iron", [85, 92]),
        ("CRP (hs)", "mg/L", 0, 3.0, "inflammation", [0.8, 0.5]),
        ("Testosterone", "ng/dL", 264, 916, "hormones", [620, 680]),
        ("DHEA-S", "ug/dL", 102, 416, "hormones", [280, 310]),
        ("Cortisol", "ug/dL", 6.2, 19.4, "hormones", [12.5, 11.8]),
        ("ALT", "U/L", 7, 56, "liver", [22, 19]),
        ("AST", "U/L", 10, 40, "liver", [24, 21]),
        ("GGT", "U/L", 0, 65, "liver", [18, 15]),
        ("Creatinine", "mg/dL", 0.74, 1.35, "kidney", [1.05, 1.02]),
        ("eGFR", "mL/min/1.73m2", 90, 120, "kidney", [105, 108]),
        ("ApoB", "mg/dL", 0, 90, "cardiovascular", [82, 75]),
        ("Lp(a)", "nmol/L", 0, 75, "cardiovascular", [28, 28]),
        ("Homocysteine", "umol/L", 0, 15, "cardiovascular", [9.2, 8.5]),
        # A couple intentionally out of range
        ("Uric Acid", "mg/dL", 3.7, 7.7, "metabolic", [8.1, 7.2]),
        ("WBC", "x10^3/uL", 3.4, 10.8, "blood", [5.2, 5.8]),
        ("RBC", "x10^6/uL", 4.14, 5.80, "blood", [4.95, 5.1]),
        ("Hemoglobin", "g/dL", 12.6, 17.7, "blood", [15.2, 15.5]),
        ("Omega-3 Index", "%", 5.5, 100, "vitamins", [4.8, 6.2]),
    ]

    for marker_name, unit, ref_low, ref_high, category, base_values in biomarkers:
        for j, td in enumerate(test_dates):
            val = base_values[j] + random.gauss(0, abs(base_values[j]) * 0.02)
            val = round(val, 1) if isinstance(base_values[j], float) else round(val, 1)

            if val < ref_low or val > ref_high:
                status = "out_of_range"
            elif ref_high and val > ref_high * 0.9:
                status = "borderline"
            else:
                status = "normal"

            upsert_record(
                session, FunctionHealthBiomarker,
                {"test_date": td, "biomarker_name": marker_name},
                {
                    "value": val,
                    "unit": unit,
                    "reference_range_low": ref_low,
                    "reference_range_high": ref_high,
                    "status": status,
                    "category": category,
                },
            )
            count += 1
    return count


def seed_all(days: int = 30, clear: bool = False) -> dict[str, int]:
    """Seed all tables with realistic sample data."""
    settings = get_settings()
    init_db(settings.database_url)
    factory = get_session_factory(settings.database_url)
    session = factory()

    if clear:
        for model in [OuraSleep, OuraActivity, OuraReadiness,
                      GarminActivity, RepCountWorkout, FunctionHealthBiomarker]:
            session.query(model).delete()
        session.commit()

    end_date = date.today() - timedelta(days=1)
    random.seed(42)  # Reproducible data

    results = {}
    try:
        results["oura_sleep"] = seed_oura_sleep(session, days, end_date)
        results["oura_activity"] = seed_oura_activity(session, days, end_date)
        results["oura_readiness"] = seed_oura_readiness(session, days, end_date)
        results["garmin_runs"] = seed_garmin_runs(session, days, end_date)
        results["repcount_workouts"] = seed_repcount_workouts(session, days, end_date)
        results["function_health"] = seed_function_health(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return results


def main():
    parser = argparse.ArgumentParser(description="Seed the database with sample health data.")
    parser.add_argument("--days", type=int, default=30, help="Number of days of data (default: 30)")
    parser.add_argument("--clear", action="store_true", help="Clear existing data before seeding")
    args = parser.parse_args()

    print(f"Seeding database with {args.days} days of sample data...")
    results = seed_all(days=args.days, clear=args.clear)
    for source, count in results.items():
        print(f"  {source}: {count} records")
    print("Done! Run the dashboard with: streamlit run src/raz_fitness/dashboard/app.py")


if __name__ == "__main__":
    main()
