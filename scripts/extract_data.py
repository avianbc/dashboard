#!/usr/bin/env python3
"""
Extract strength training data from MyApp.db and generate training_data.json
for the dashboard visualization.
"""

import sqlite3
import json
import argparse
import os
from datetime import datetime
import sys

# Paths relative to the scripts folder
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(SCRIPT_DIR, '..', 'data', 'MyApp.db')
OUTPUT_DIR = os.path.join(SCRIPT_DIR, '..', 'static', 'data')
OUTPUT_PATH = os.path.join(OUTPUT_DIR, 'training_data.json')

# Big 3 exercise name variations
SQUAT_NAMES = ['Squat', 'Back Squat', 'Front Squat', 'Squats']
BENCH_NAMES = ['Bench Press', 'Bench', 'Flat Bench Press']
DEADLIFT_NAMES = ['Deadlift', 'Conventional Deadlift', 'Deadlifts']
OHP_NAMES = ['Overhead Press', 'OHP', 'Military Press', 'Standing Press', 'Shoulder Press', 'Barbell Overhead Press']

def connect_db(db_path=DB_PATH):
    """Connect to the SQLite database."""
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error as e:
        print(f"Error connecting to database: {e}")
        sys.exit(1)

def ms_to_date(ms):
    """Convert milliseconds timestamp to YYYY-MM-DD string."""
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000).strftime('%Y-%m-%d')

def get_summary_stats(conn):
    """Calculate summary statistics."""
    cursor = conn.cursor()

    # Total workouts
    cursor.execute("SELECT COUNT(*) as count FROM history")
    total_workouts = cursor.fetchone()['count']

    # Total sets (excluding warmups: reps = -1)
    cursor.execute("""
        SELECT COUNT(*) as count
        FROM history_exercises
        WHERE reps > 0
    """)
    total_sets = cursor.fetchone()['count']

    # Total volume in lbs and kg
    cursor.execute("""
        SELECT
            SUM(weightlb * reps) as total_volume_lbs,
            SUM(weightkg * reps) as total_volume_kg
        FROM history_exercises
        WHERE reps > 0
        AND weightlb IS NOT NULL
        AND weightkg IS NOT NULL
    """)
    volume_row = cursor.fetchone()
    total_volume_lbs = round(volume_row['total_volume_lbs'] or 0, 2)
    total_volume_kg = round(volume_row['total_volume_kg'] or 0, 2)

    # Total hours (duration is in minutes)
    cursor.execute("SELECT SUM(duration) as total_minutes FROM history WHERE duration IS NOT NULL")
    total_minutes = cursor.fetchone()['total_minutes'] or 0
    total_hours = round(total_minutes / 60, 1)

    # Date range
    cursor.execute("SELECT MIN(date) as first, MAX(date) as last FROM history")
    date_range = cursor.fetchone()
    first_workout = ms_to_date(date_range['first'])
    last_workout = ms_to_date(date_range['last'])

    # Calculate derived statistics
    avg_workout_duration = round(total_minutes / total_workouts, 1) if total_workouts > 0 else 0
    avg_volume_per_workout_lbs = round(total_volume_lbs / total_workouts, 2) if total_workouts > 0 else 0
    avg_volume_per_workout_kg = round(total_volume_kg / total_workouts, 2) if total_workouts > 0 else 0
    avg_sets_per_workout = round(total_sets / total_workouts, 1) if total_workouts > 0 else 0

    # Calculate workouts per week average
    if date_range['first'] and date_range['last']:
        first_date = datetime.fromtimestamp(date_range['first'] / 1000)
        last_date = datetime.fromtimestamp(date_range['last'] / 1000)
        total_days = (last_date - first_date).days + 1
        total_weeks = total_days / 7
        workouts_per_week_avg = round(total_workouts / total_weeks, 1) if total_weeks > 0 else 0
    else:
        workouts_per_week_avg = 0

    # Total reps ever
    cursor.execute("SELECT SUM(reps) as total_reps FROM history_exercises WHERE reps > 0")
    total_reps = cursor.fetchone()['total_reps'] or 0

    # Total tons (lbs / 2000)
    total_tons = round(total_volume_lbs / 2000, 1) if total_volume_lbs > 0 else 0

    # Best month ever
    cursor.execute("""
        SELECT
            strftime('%Y-%m', h.date/1000, 'unixepoch') as month,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY month
        ORDER BY volume_lbs DESC
        LIMIT 1
    """)
    best_month_row = cursor.fetchone()
    best_month_ever = None
    if best_month_row:
        best_month_ever = {
            'month': best_month_row['month'],
            'volumeLbs': round(best_month_row['volume_lbs'] or 0, 2),
            'volumeKg': round(best_month_row['volume_kg'] or 0, 2)
        }

    # Best year ever
    cursor.execute("""
        SELECT
            strftime('%Y', h.date/1000, 'unixepoch') as year,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            COUNT(DISTINCT h.id) as workouts
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY year
        ORDER BY volume_lbs DESC
        LIMIT 1
    """)
    best_year_row = cursor.fetchone()
    best_year_ever = None
    if best_year_row:
        best_year_ever = {
            'year': int(best_year_row['year']),
            'volumeLbs': round(best_year_row['volume_lbs'] or 0, 2),
            'volumeKg': round(best_year_row['volume_kg'] or 0, 2),
            'workouts': best_year_row['workouts']
        }

    return {
        'totalWorkouts': total_workouts,
        'totalSets': total_sets,
        'totalVolumeLbs': total_volume_lbs,
        'totalVolumeKg': total_volume_kg,
        'totalHours': total_hours,
        'totalReps': total_reps,
        'totalTons': total_tons,
        'bestMonthEver': best_month_ever,
        'bestYearEver': best_year_ever,
        'firstWorkout': first_workout,
        'lastWorkout': last_workout,
        'avgWorkoutDuration': avg_workout_duration,
        'avgVolumePerWorkoutLbs': avg_volume_per_workout_lbs,
        'avgVolumePerWorkoutKg': avg_volume_per_workout_kg,
        'avgSetsPerWorkout': avg_sets_per_workout,
        'workoutsPerWeekAvg': workouts_per_week_avg
    }

def get_volume_time_series(conn):
    """Calculate volume aggregations over time."""
    cursor = conn.cursor()

    # Daily aggregations
    cursor.execute("""
        SELECT
            date(h.date/1000, 'unixepoch') as workout_date,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            COUNT(DISTINCT h.id) as workout_count
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY workout_date
        ORDER BY workout_date
    """)

    daily = []
    for row in cursor.fetchall():
        daily.append({
            'date': row['workout_date'],
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'workouts': row['workout_count']
        })

    # Weekly aggregations
    cursor.execute("""
        SELECT
            strftime('%Y-W%W', h.date/1000, 'unixepoch') as week,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            COUNT(DISTINCT h.id) as workout_count
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY week
        ORDER BY week
    """)

    weekly = []
    for row in cursor.fetchall():
        weekly.append({
            'week': row['week'],
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'workouts': row['workout_count']
        })

    # Monthly aggregations
    cursor.execute("""
        SELECT
            strftime('%Y-%m', h.date/1000, 'unixepoch') as month,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            COUNT(DISTINCT h.id) as workout_count
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY month
        ORDER BY month
    """)

    monthly = []
    for row in cursor.fetchall():
        monthly.append({
            'month': row['month'],
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'workouts': row['workout_count']
        })

    # Yearly aggregations
    cursor.execute("""
        SELECT
            strftime('%Y', h.date/1000, 'unixepoch') as year,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            COUNT(DISTINCT h.id) as workout_count
        FROM history h
        JOIN history_exercises he ON h.id = he.history_id
        WHERE he.reps > 0
        GROUP BY year
        ORDER BY year
    """)

    yearly = []
    for row in cursor.fetchall():
        yearly.append({
            'year': int(row['year']),
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'workouts': row['workout_count']
        })

    return {
        'daily': daily,
        'weekly': weekly,
        'monthly': monthly,
        'yearly': yearly
    }

def get_workout_calendar(conn):
    """Generate workout calendar data for heatmap."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            date(h.date/1000, 'unixepoch') as workout_date,
            COUNT(DISTINCT h.id) as workout_count,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg
        FROM history h
        LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
        GROUP BY workout_date
        ORDER BY workout_date
    """)

    calendar = {}
    for row in cursor.fetchall():
        calendar[row['workout_date']] = {
            'count': row['workout_count'],
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2)
        }

    return calendar

def get_exercise_progress(conn):
    """Get exercise-specific statistics and PR history."""
    cursor = conn.cursor()

    # Get all exercises with their total volume
    cursor.execute("""
        SELECT
            e.exercise_name,
            SUM(he.weightlb * he.reps) as total_volume_lbs,
            SUM(he.weightkg * he.reps) as total_volume_kg,
            MIN(date(h.date/1000, 'unixepoch')) as first_performed,
            MAX(date(h.date/1000, 'unixepoch')) as last_performed
        FROM exercises e
        JOIN history_exercises he ON e.id = he.exercise_id
        JOIN history h ON he.history_id = h.id
        WHERE he.reps > 0
        GROUP BY e.exercise_name
        ORDER BY total_volume_lbs DESC
    """)

    exercise_progress = {}

    for row in cursor.fetchall():
        exercise_name = row['exercise_name']

        # Get PR history for this exercise (max weight for each rep range)
        cursor.execute("""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                he.weightlb,
                he.weightkg,
                he.reps
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE e.exercise_name = ? AND he.reps > 0
            ORDER BY h.date, he.weightlb DESC
        """, (exercise_name,))

        # Track PRs (best weight for each rep count)
        prs_by_reps = {}
        prs = []

        for pr_row in cursor.fetchall():
            reps = pr_row['reps']
            weight_lbs = pr_row['weightlb'] or 0
            weight_kg = pr_row['weightkg'] or 0

            if reps not in prs_by_reps or weight_lbs > prs_by_reps[reps]['weightLbs']:
                prs_by_reps[reps] = {
                    'date': pr_row['workout_date'],
                    'weightLbs': round(weight_lbs, 2),
                    'weightKg': round(weight_kg, 2),
                    'reps': reps
                }

        # Convert to sorted list
        prs = sorted(prs_by_reps.values(), key=lambda x: x['date'])

        exercise_progress[exercise_name] = {
            'totalVolumeLbs': round(row['total_volume_lbs'] or 0, 2),
            'totalVolumeKg': round(row['total_volume_kg'] or 0, 2),
            'firstPerformed': row['first_performed'],
            'lastPerformed': row['last_performed'],
            'prs': prs
        }

    return exercise_progress

def calculate_e1rm(weight, reps):
    """Calculate estimated 1RM using Epley formula.

    Note: E1RM formulas become increasingly inaccurate above 5-6 reps.
    We cap calculations at 8 reps for reasonable accuracy.
    - 1-5 reps: ±5% accuracy
    - 6-8 reps: ±10% accuracy
    - 9+ reps: Poor accuracy, not recommended
    """
    if reps == 1:
        return weight
    # Epley formula: weight × (1 + reps/30)
    return weight * (1 + reps / 30)

def calculate_wilks(total_kg, bodyweight_kg, is_male=True):
    """Calculate Wilks score for powerlifting total.

    Uses the Wilks formula to normalize a powerlifting total based on body weight.
    This allows comparison between lifters of different weights.
    """
    if total_kg <= 0 or bodyweight_kg <= 0:
        return 0

    x = bodyweight_kg

    # Wilks coefficients (male)
    if is_male:
        a = -216.0475144
        b = 16.2606339
        c = -0.002388645
        d = -0.00113732
        e = 7.01863e-06
        f = -1.291e-08
    else:
        # Female coefficients
        a = 594.31747775582
        b = -27.23842536447
        c = 0.82112226871
        d = -0.00930733913
        e = 4.731582e-05
        f = -9.054e-08

    coeff = 500 / (a + b*x + c*x**2 + d*x**3 + e*x**4 + f*x**5)

    return round(total_kg * coeff, 2)

def get_big_three_e1rm(conn):
    """Get estimated 1RM data for Big 3 lifts from every workout."""
    cursor = conn.cursor()
    big_three_e1rm = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get all sets for this exercise
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                he.weightlb,
                he.weightkg,
                he.reps,
                e.exercise_name
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            ORDER BY h.date
        """, name_list)

        rows = cursor.fetchall()
        if not rows:
            continue

        # Group by workout date and find best e1RM per workout
        workout_e1rms = {}
        for row in rows:
            date = row['workout_date']
            weight_lbs = row['weightlb'] or 0
            weight_kg = row['weightkg'] or 0
            reps = row['reps']

            # Skip sets with more than 8 reps (e1RM formula less accurate)
            # E1RM accuracy degrades significantly above 6-8 reps
            if reps > 8:
                continue

            e1rm_lbs = calculate_e1rm(weight_lbs, reps)
            e1rm_kg = calculate_e1rm(weight_kg, reps)

            if date not in workout_e1rms or e1rm_lbs > workout_e1rms[date]['e1rmLbs']:
                workout_e1rms[date] = {
                    'date': date,
                    'e1rmLbs': round(e1rm_lbs, 2),
                    'e1rmKg': round(e1rm_kg, 2),
                    'actualWeightLbs': round(weight_lbs, 2),
                    'actualWeightKg': round(weight_kg, 2),
                    'reps': reps
                }

        # Convert to sorted list
        e1rm_data = sorted(workout_e1rms.values(), key=lambda x: x['date'])

        if e1rm_data:
            big_three_e1rm[canonical_name] = {
                'exerciseName': rows[0]['exercise_name'],
                'e1rmHistory': e1rm_data
            }

    return big_three_e1rm

def get_big_three_volume(conn):
    """Get volume time series for Big 3 lifts (daily aggregation)."""
    cursor = conn.cursor()
    big_three_volume = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get daily volume for this exercise
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                SUM(he.weightlb * he.reps) as volume_lbs,
                SUM(he.weightkg * he.reps) as volume_kg,
                e.exercise_name
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            GROUP BY workout_date
            ORDER BY workout_date
        """, name_list)

        rows = cursor.fetchall()
        if not rows:
            continue

        daily_volume = []
        for row in rows:
            daily_volume.append({
                'date': row['workout_date'],
                'volumeLbs': round(row['volume_lbs'] or 0, 2),
                'volumeKg': round(row['volume_kg'] or 0, 2)
            })

        if daily_volume:
            big_three_volume[canonical_name] = {
                'exerciseName': rows[0]['exercise_name'],
                'dailyVolume': daily_volume
            }

    return big_three_volume



def get_programs(conn):
    """Get program history and statistics."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            p.id as program_id,
            p.routine as name,
            MIN(date(h.date/1000, 'unixepoch')) as start_date,
            MAX(date(h.date/1000, 'unixepoch')) as end_date,
            COUNT(DISTINCT h.id) as workout_count,
            SUM(he.weightlb * he.reps) as total_volume_lbs,
            SUM(he.weightkg * he.reps) as total_volume_kg
        FROM programs p
        JOIN history h ON p.id = h.program_id
        LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
        GROUP BY p.id, p.routine
        ORDER BY start_date
    """)

    programs = []
    for row in cursor.fetchall():
        program_id = row['program_id']
        start_date = row['start_date']
        end_date = row['end_date']

        # Count unique PRs set during this program's date range (distinct exercise+rep combinations where weight increased)
        # Only count reps 1-8 for consistency with E1RM accuracy standards
        cursor.execute("""
            SELECT COUNT(DISTINCT exercise_id || '-' || reps) as pr_count
            FROM (
                SELECT
                    date(h.date/1000, 'unixepoch') as pr_date,
                    he.exercise_id,
                    he.reps,
                    MAX(he.weightlb) as max_weight_day,
                    MAX(MAX(he.weightlb)) OVER (
                        PARTITION BY he.exercise_id, he.reps
                        ORDER BY h.date
                        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                    ) as prev_max
                FROM history_exercises he
                JOIN history h ON he.history_id = h.id
                WHERE he.reps > 0 AND he.reps <= 8
                GROUP BY he.exercise_id, he.reps, h.date
            ) subq
            WHERE prev_max IS NOT NULL AND max_weight_day > prev_max
            AND pr_date BETWEEN ? AND ?
        """, (start_date, end_date))

        pr_count = cursor.fetchone()['pr_count']

        programs.append({
            'name': row['name'],
            'startDate': start_date,
            'endDate': end_date,
            'workouts': row['workout_count'],
            'totalVolumeLbs': round(row['total_volume_lbs'] or 0, 2),
            'totalVolumeKg': round(row['total_volume_kg'] or 0, 2),
            'prsSet': pr_count
        })

    return programs

def get_workouts_by_day_of_week(conn):
    """Calculate average volume and frequency by day of week."""
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            CAST(strftime('%w', h.date/1000, 'unixepoch') AS INTEGER) as day_num,
            CASE CAST(strftime('%w', h.date/1000, 'unixepoch') AS INTEGER)
                WHEN 0 THEN 'Sunday'
                WHEN 1 THEN 'Monday'
                WHEN 2 THEN 'Tuesday'
                WHEN 3 THEN 'Wednesday'
                WHEN 4 THEN 'Thursday'
                WHEN 5 THEN 'Friday'
                WHEN 6 THEN 'Saturday'
            END as day_name,
            COUNT(DISTINCT h.id) as workout_count,
            AVG(daily_volume_lbs) as avg_volume_lbs,
            AVG(daily_volume_kg) as avg_volume_kg
        FROM history h
        LEFT JOIN (
            SELECT
                history_id,
                SUM(weightlb * reps) as daily_volume_lbs,
                SUM(weightkg * reps) as daily_volume_kg
            FROM history_exercises
            WHERE reps > 0
            GROUP BY history_id
        ) volumes ON h.id = volumes.history_id
        GROUP BY day_num
        ORDER BY day_num
    """)

    by_day = {}
    for row in cursor.fetchall():
        by_day[row['day_name']] = {
            'count': row['workout_count'],
            'avgVolumeLbs': round(row['avg_volume_lbs'] or 0, 2),
            'avgVolumeKg': round(row['avg_volume_kg'] or 0, 2)
        }

    return by_day

def get_notable_workouts(conn):
    """Identify notable workouts (volume records, set records, comebacks)."""
    cursor = conn.cursor()
    notable = []

    # Top 5 Volume Records
    cursor.execute("""
        SELECT
            date(h.date/1000, 'unixepoch') as workout_date,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            p.routine as program_name
        FROM history h
        LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
        LEFT JOIN programs p ON h.program_id = p.id
        GROUP BY h.id
        ORDER BY volume_lbs DESC
        LIMIT 5
    """)

    for i, row in enumerate(cursor.fetchall(), 1):
        notable.append({
            'date': row['workout_date'],
            'reason': f'Volume Record #{i}',
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'details': row['program_name'] or 'Unknown Program',
            'category': 'volume'
        })

    # Top 5 Most Sets
    cursor.execute("""
        SELECT
            date(h.date/1000, 'unixepoch') as workout_date,
            COUNT(*) as set_count,
            SUM(he.weightlb * he.reps) as volume_lbs,
            SUM(he.weightkg * he.reps) as volume_kg,
            p.routine as program_name
        FROM history h
        LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
        LEFT JOIN programs p ON h.program_id = p.id
        GROUP BY h.id
        ORDER BY set_count DESC
        LIMIT 5
    """)

    for i, row in enumerate(cursor.fetchall(), 1):
        notable.append({
            'date': row['workout_date'],
            'reason': f'Most Sets #{i} ({row["set_count"]} sets)',
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'details': row['program_name'] or 'Unknown Program',
            'category': 'sets'
        })

    # Find comeback workouts (first workout after 14+ day gap)
    cursor.execute("""
        SELECT
            workout_date,
            volume_lbs,
            volume_kg,
            program_name,
            days_gap
        FROM (
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                SUM(he.weightlb * he.reps) as volume_lbs,
                SUM(he.weightkg * he.reps) as volume_kg,
                p.routine as program_name,
                JULIANDAY(datetime(h.date/1000, 'unixepoch')) - JULIANDAY(LAG(datetime(h.date/1000, 'unixepoch')) OVER (ORDER BY h.date)) as days_gap
            FROM history h
            LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
            LEFT JOIN programs p ON h.program_id = p.id
            GROUP BY h.id
        ) subq
        WHERE days_gap >= 14
        ORDER BY workout_date DESC
        LIMIT 5
    """)

    for row in cursor.fetchall():
        notable.append({
            'date': row['workout_date'],
            'reason': f'Comeback ({int(row["days_gap"])} days off)',
            'volumeLbs': round(row['volume_lbs'] or 0, 2),
            'volumeKg': round(row['volume_kg'] or 0, 2),
            'details': row['program_name'] or 'Unknown Program',
            'category': 'comeback'
        })

    # Sort by date descending
    notable.sort(key=lambda x: x['date'], reverse=True)

    return notable

def get_milestones(conn, summary):
    """Calculate volume and workout count milestones."""
    cursor = conn.cursor()

    # Get cumulative volume over time
    cursor.execute("""
        SELECT
            date(h.date/1000, 'unixepoch') as workout_date,
            SUM(he.weightlb * he.reps) as volume_lbs
        FROM history h
        LEFT JOIN history_exercises he ON h.id = he.history_id AND he.reps > 0
        GROUP BY h.id
        ORDER BY h.date
    """)

    milestones = []
    cumulative_volume = 0
    workout_count = 0
    volume_milestones = [100000, 250000, 500000, 750000, 1000000, 1500000, 2000000, 2500000, 3000000, 4000000, 5000000, 6000000, 7000000]
    workout_milestones = [100, 250, 500, 750, 1000, 1250, 1500]

    volume_idx = 0
    workout_idx = 0

    for row in cursor.fetchall():
        cumulative_volume += (row['volume_lbs'] or 0)
        workout_count += 1

        # Check volume milestones
        while volume_idx < len(volume_milestones) and cumulative_volume >= volume_milestones[volume_idx]:
            milestones.append({
                'date': row['workout_date'],
                'milestone': f'{volume_milestones[volume_idx]:,} lbs total volume',
                'type': 'volume',
                'icon': '<i class="fa-solid fa-chart-column"></i>'
            })
            volume_idx += 1

        # Check workout count milestones
        while workout_idx < len(workout_milestones) and workout_count >= workout_milestones[workout_idx]:
            milestones.append({
                'date': row['workout_date'],
                'milestone': f'{workout_milestones[workout_idx]} workouts completed',
                'type': 'workouts',
                'icon': '<i class="fa-solid fa-dumbbell"></i>'
            })
            workout_idx += 1

    # Sort by date
    milestones.sort(key=lambda x: x['date'])

    return milestones

def get_plate_milestones(conn):
    """Calculate when plate milestones were first achieved for Big 3 lifts."""
    cursor = conn.cursor()

    # Plate thresholds in lbs
    plate_thresholds = {
        1: 135,   # 1 plate per side
        2: 225,   # 2 plates per side
        3: 315,   # 3 plates per side
        4: 405,   # 4 plates per side
        5: 495,   # 5 plates per side
    }

    plate_milestones = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get all sets ordered by date
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                MAX(he.weightlb) as max_weight_lbs,
                MAX(he.weightkg) as max_weight_kg
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            GROUP BY workout_date
            ORDER BY h.date
        """, name_list)

        rows = cursor.fetchall()
        if not rows:
            continue

        achieved = {}
        for row in rows:
            max_weight = row['max_weight_lbs'] or 0
            for plates, threshold in plate_thresholds.items():
                if plates not in achieved and max_weight >= threshold:
                    achieved[plates] = {
                        'date': row['workout_date'],
                        'weightLbs': threshold,
                        'weightKg': round(threshold * 0.453592, 1),
                        'actualWeightLbs': round(max_weight, 2),
                        'actualWeightKg': round(row['max_weight_kg'] or 0, 2)
                    }

        plate_milestones[canonical_name] = achieved

    return plate_milestones

def get_powerlifting_totals(conn):
    """Calculate combined S+B+D totals over time for 1000 lb club tracking."""
    cursor = conn.cursor()

    # Get all e1RM data for each lift by date
    lift_e1rms = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES)]:
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                he.weightlb,
                he.weightkg,
                he.reps
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0 AND he.reps <= 8
            ORDER BY h.date
        """, name_list)

        # Track best e1RM for each workout date
        workout_e1rms = {}
        for row in cursor.fetchall():
            date = row['workout_date']
            weight_lbs = row['weightlb'] or 0
            weight_kg = row['weightkg'] or 0
            reps = row['reps']

            e1rm_lbs = calculate_e1rm(weight_lbs, reps)
            e1rm_kg = calculate_e1rm(weight_kg, reps)

            if date not in workout_e1rms or e1rm_lbs > workout_e1rms[date]['lbs']:
                workout_e1rms[date] = {'lbs': e1rm_lbs, 'kg': e1rm_kg}

        lift_e1rms[canonical_name] = workout_e1rms

    # Get all unique dates and track running max for each lift
    all_dates = set()
    for lift_data in lift_e1rms.values():
        all_dates.update(lift_data.keys())
    all_dates = sorted(all_dates)

    # Calculate running total for each date
    totals_history = []
    running_max = {'squat': 0, 'bench': 0, 'deadlift': 0}
    running_max_kg = {'squat': 0, 'bench': 0, 'deadlift': 0}

    club_milestones = {
        500: None,
        750: None,
        1000: None,
        1100: None,
        1200: None,
        1300: None,
        1400: None,
        1500: None,
    }

    for date in all_dates:
        # Update running max for any lift trained on this date
        for lift in ['squat', 'bench', 'deadlift']:
            if date in lift_e1rms.get(lift, {}):
                if lift_e1rms[lift][date]['lbs'] > running_max[lift]:
                    running_max[lift] = lift_e1rms[lift][date]['lbs']
                    running_max_kg[lift] = lift_e1rms[lift][date]['kg']

        total_lbs = sum(running_max.values())
        total_kg = sum(running_max_kg.values())

        totals_history.append({
            'date': date,
            'totalLbs': round(total_lbs, 2),
            'totalKg': round(total_kg, 2),
            'squatE1rm': round(running_max['squat'], 2),
            'benchE1rm': round(running_max['bench'], 2),
            'deadliftE1rm': round(running_max['deadlift'], 2)
        })

        # Check club milestones
        for threshold in sorted(club_milestones.keys()):
            if club_milestones[threshold] is None and total_lbs >= threshold:
                club_milestones[threshold] = {
                    'date': date,
                    'totalLbs': round(total_lbs, 2),
                    'totalKg': round(total_kg, 2),
                    'squat': round(running_max['squat'], 2),
                    'bench': round(running_max['bench'], 2),
                    'deadlift': round(running_max['deadlift'], 2)
                }

    # Get current (latest) total
    current = totals_history[-1] if totals_history else None
    peak = max(totals_history, key=lambda x: x['totalLbs']) if totals_history else None

    return {
        'history': totals_history,
        'current': current,
        'peak': peak,
        'clubMilestones': {k: v for k, v in club_milestones.items() if v is not None}
    }

def get_all_time_prs(conn):
    """Get all-time PR records for Big 3 lifts."""
    cursor = conn.cursor()

    all_time_prs = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get max weight for each rep range with the date it was achieved
        cursor.execute(f"""
            SELECT
                he.reps,
                he.weightlb as weight_lbs,
                he.weightkg as weight_kg,
                date(h.date/1000, 'unixepoch') as pr_date
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0 AND he.reps <= 8
            AND he.weightlb = (
                SELECT MAX(he2.weightlb)
                FROM history_exercises he2
                JOIN exercises e2 ON he2.exercise_id = e2.id
                WHERE LOWER(e2.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
                AND he2.reps = he.reps
            )
            GROUP BY he.reps
            ORDER BY he.reps
        """, name_list + name_list)

        rep_prs = {}
        for row in cursor.fetchall():
            reps = row['reps']
            weight_lbs = row['weight_lbs'] or 0
            weight_kg = row['weight_kg'] or 0
            e1rm_lbs = calculate_e1rm(weight_lbs, reps)
            e1rm_kg = calculate_e1rm(weight_kg, reps)

            rep_prs[reps] = {
                'weightLbs': round(weight_lbs, 2),
                'weightKg': round(weight_kg, 2),
                'e1rmLbs': round(e1rm_lbs, 2),
                'e1rmKg': round(e1rm_kg, 2),
                'date': row['pr_date']
            }

        # Get absolute max weight ever lifted (any reps) with the date
        cursor.execute(f"""
            SELECT
                he.weightlb as max_weight_lbs,
                he.weightkg as max_weight_kg,
                date(h.date/1000, 'unixepoch') as achieved_date
            FROM history_exercises he
            JOIN history h ON he.history_id = h.id
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            ORDER BY he.weightlb DESC
            LIMIT 1
        """, name_list)

        max_row = cursor.fetchone()
        max_ever = {
            'weightLbs': round(max_row['max_weight_lbs'] or 0, 2) if max_row else 0,
            'weightKg': round(max_row['max_weight_kg'] or 0, 2) if max_row else 0,
            'date': max_row['achieved_date'] if max_row else None
        }

        # Find best e1RM with full details for chart markers
        best_e1rm = None
        if rep_prs:
            best_reps = max(rep_prs.keys(), key=lambda r: rep_prs[r]['e1rmLbs'])
            best_pr = rep_prs[best_reps]
            best_e1rm = {
                'date': best_pr['date'],
                'e1rmLbs': best_pr['e1rmLbs'],
                'e1rmKg': best_pr['e1rmKg'],
                'actualWeightLbs': best_pr['weightLbs'],
                'actualWeightKg': best_pr['weightKg'],
                'reps': best_reps
            }

        all_time_prs[canonical_name] = {
            'repPRs': rep_prs,
            'maxEver': max_ever,
            'bestE1rm': best_e1rm
        }

    return all_time_prs

def get_days_since_last_pr(conn):
    """Calculate days since most recent PR for each Big 3 lift."""
    from datetime import datetime, date
    cursor = conn.cursor()

    days_since = {}
    today = date.today()

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES), ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get most recent PR date for this lift
        cursor.execute(f"""
            SELECT MAX(date(h.date/1000, 'unixepoch')) as latest_pr_date
            FROM (
                SELECT
                    h.date,
                    he.weightlb,
                    he.reps,
                    MAX(he.weightlb) OVER (
                        PARTITION BY he.reps
                        ORDER BY h.date
                        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                    ) as prev_max
                FROM history_exercises he
                JOIN history h ON he.history_id = h.id
                JOIN exercises e ON he.exercise_id = e.id
                WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
                AND he.reps > 0 AND he.reps <= 8
            ) subq
            JOIN history h ON subq.date = h.date
            WHERE prev_max IS NULL OR weightlb > prev_max
        """, name_list)

        result = cursor.fetchone()
        if result and result['latest_pr_date']:
            latest_pr = datetime.strptime(result['latest_pr_date'], '%Y-%m-%d').date()
            days_since[canonical_name] = (today - latest_pr).days
        else:
            days_since[canonical_name] = None

    return days_since

def get_bar_travel_stats(conn):
    """Calculate bar travel distance statistics for Big 4 lifts."""
    cursor = conn.cursor()

    # Bar travel distance per rep in inches (measured by user)
    # These are full rep distances (down + up for squat/bench, up + down for deadlift/ohp)
    BAR_TRAVEL_INCHES = {
        'squat': 47,        # 23.5" down + 23.5" up
        'bench': 38,        # 19" down + 19" up
        'deadlift': 50.3,   # (34" - 8.85") × 2 = 25.15" × 2
        'ohp': 48,          # 24" up + 24" down
    }

    # Landmark heights in inches for fun comparisons
    LANDMARKS = {
        'everest': 29032 * 12,      # 29,032 feet = 348,384 inches
        'empire_state': 1454 * 12,  # 1,454 feet = 17,448 inches
        'statue_liberty': 305 * 12, # 305 feet = 3,660 inches
        'eiffel_tower': 1083 * 12,  # 1,083 feet = 12,996 inches
        'big_ben': 316 * 12,        # 316 feet = 3,792 inches
    }

    bar_travel = {}
    total_distance_inches = 0

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES),
                                        ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get total reps for this exercise
        cursor.execute(f"""
            SELECT SUM(he.reps) as total_reps
            FROM history_exercises he
            JOIN exercises e ON he.exercise_id = e.id
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
        """, name_list)

        row = cursor.fetchone()
        total_reps = row['total_reps'] or 0

        distance_per_rep = BAR_TRAVEL_INCHES.get(canonical_name, 0)
        total_inches = total_reps * distance_per_rep
        total_distance_inches += total_inches

        # Convert to various units
        total_feet = total_inches / 12
        total_miles = total_feet / 5280
        total_meters = total_inches * 0.0254
        total_km = total_meters / 1000

        bar_travel[canonical_name] = {
            'totalReps': total_reps,
            'distancePerRepInches': distance_per_rep,
            'totalInches': round(total_inches, 2),
            'totalFeet': round(total_feet, 2),
            'totalMiles': round(total_miles, 2),
            'totalMeters': round(total_meters, 2),
            'totalKm': round(total_km, 2),
        }

    # Calculate totals across all lifts
    total_feet = total_distance_inches / 12
    total_miles = total_feet / 5280
    total_meters = total_distance_inches * 0.0254
    total_km = total_meters / 1000

    # Fun landmark comparisons
    everest_climbs = total_distance_inches / LANDMARKS['everest']
    empire_state_climbs = total_distance_inches / LANDMARKS['empire_state']
    eiffel_tower_climbs = total_distance_inches / LANDMARKS['eiffel_tower']
    statue_liberty_climbs = total_distance_inches / LANDMARKS['statue_liberty']

    return {
        'byLift': bar_travel,
        'total': {
            'inches': round(total_distance_inches, 2),
            'feet': round(total_feet, 2),
            'miles': round(total_miles, 2),
            'meters': round(total_meters, 2),
            'km': round(total_km, 2),
        },
        'landmarks': {
            'everestClimbs': round(everest_climbs, 2),
            'empireStateClimbs': round(empire_state_climbs, 1),
            'eiffelTowerClimbs': round(eiffel_tower_climbs, 1),
            'statueOfLibertyClimbs': round(statue_liberty_climbs, 1),
        },
        'distancePerRepInches': BAR_TRAVEL_INCHES,
    }

def get_body_weight_data(conn):
    """Extract body weight data and calculate relative strength metrics."""
    cursor = conn.cursor()

    # Get body weight timeline (monthly averages)
    cursor.execute("""
        SELECT
            strftime('%Y-%m', date/1000, 'unixepoch') as month,
            MIN(weightlb) as min_lbs,
            MAX(weightlb) as max_lbs,
            AVG(weightlb) as avg_lbs,
            MIN(weightkg) as min_kg,
            MAX(weightkg) as max_kg,
            AVG(weightkg) as avg_kg,
            COUNT(*) as entries
        FROM body_weight
        GROUP BY month
        ORDER BY month
    """)

    monthly_timeline = []
    for row in cursor.fetchall():
        monthly_timeline.append({
            'month': row['month'],
            'minLbs': round(row['min_lbs'] or 0, 1),
            'maxLbs': round(row['max_lbs'] or 0, 1),
            'avgLbs': round(row['avg_lbs'] or 0, 1),
            'minKg': round(row['min_kg'] or 0, 1),
            'maxKg': round(row['max_kg'] or 0, 1),
            'avgKg': round(row['avg_kg'] or 0, 1),
            'entries': row['entries']
        })

    # Get current body weight (most recent)
    cursor.execute("""
        SELECT weightlb, weightkg, date(date/1000, 'unixepoch') as date
        FROM body_weight
        ORDER BY date DESC
        LIMIT 1
    """)
    current_row = cursor.fetchone()
    current_bw = {
        'lbs': round(current_row['weightlb'], 1) if current_row else None,
        'kg': round(current_row['weightkg'], 1) if current_row else None,
        'date': current_row['date'] if current_row else None
    }

    # Get earliest body weight
    cursor.execute("""
        SELECT weightlb, weightkg, date(date/1000, 'unixepoch') as date
        FROM body_weight
        ORDER BY date ASC
        LIMIT 1
    """)
    first_row = cursor.fetchone()
    starting_bw = {
        'lbs': round(first_row['weightlb'], 1) if first_row else None,
        'kg': round(first_row['weightkg'], 1) if first_row else None,
        'date': first_row['date'] if first_row else None
    }

    # Get body weight stats
    cursor.execute("""
        SELECT
            MIN(weightlb) as min_lbs,
            MAX(weightlb) as max_lbs,
            AVG(weightlb) as avg_lbs,
            MIN(weightkg) as min_kg,
            MAX(weightkg) as max_kg,
            AVG(weightkg) as avg_kg,
            COUNT(*) as total_entries
        FROM body_weight
    """)
    stats_row = cursor.fetchone()
    bw_stats = {
        'minLbs': round(stats_row['min_lbs'] or 0, 1),
        'maxLbs': round(stats_row['max_lbs'] or 0, 1),
        'avgLbs': round(stats_row['avg_lbs'] or 0, 1),
        'minKg': round(stats_row['min_kg'] or 0, 1),
        'maxKg': round(stats_row['max_kg'] or 0, 1),
        'avgKg': round(stats_row['avg_kg'] or 0, 1),
        'totalEntries': stats_row['total_entries']
    }

    # Detect stale periods (where body weight doesn't change for 30+ days)
    cursor.execute("""
        SELECT
            weightlb,
            MIN(date(date/1000, 'unixepoch')) as start_date,
            MAX(date(date/1000, 'unixepoch')) as end_date,
            COUNT(*) as count
        FROM body_weight
        GROUP BY weightlb
        HAVING COUNT(*) > 30
        ORDER BY count DESC
    """)

    stale_periods = []
    for row in cursor.fetchall():
        stale_periods.append({
            'weightLbs': round(row['weightlb'], 1),
            'startDate': row['start_date'],
            'endDate': row['end_date'],
            'count': row['count']
        })

    return {
        'current': current_bw,
        'starting': starting_bw,
        'stats': bw_stats,
        'monthlyTimeline': monthly_timeline,
        'stalePeriods': stale_periods
    }

def get_relative_strength(conn):
    """Calculate relative strength metrics (body weight multiples) for Big 3."""
    cursor = conn.cursor()

    relative_strength = {}

    for canonical_name, name_list in [('squat', SQUAT_NAMES), ('bench', BENCH_NAMES),
                                        ('deadlift', DEADLIFT_NAMES), ('ohp', OHP_NAMES)]:
        # Get best body weight multiple for each workout
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                MAX(he.weightlb) as max_lift_lbs,
                MAX(he.weightkg) as max_lift_kg,
                bw.weightlb as body_weight_lbs,
                bw.weightkg as body_weight_kg,
                ROUND(MAX(he.weightlb) / bw.weightlb, 2) as bw_multiple
            FROM history h
            JOIN history_exercises he ON h.id = he.history_id
            JOIN exercises e ON he.exercise_id = e.id
            LEFT JOIN body_weight bw ON date(h.date/1000, 'unixepoch') = date(bw.date/1000, 'unixepoch')
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            AND bw.weightlb IS NOT NULL
            GROUP BY h.id
            ORDER BY bw_multiple DESC
            LIMIT 1
        """, name_list)

        best_row = cursor.fetchone()

        # Get timeline of BW multiples (monthly bests) using subquery
        cursor.execute(f"""
            SELECT
                month,
                MAX(max_lift_lbs) as max_lift_lbs,
                MAX(max_lift_kg) as max_lift_kg,
                AVG(body_weight_lbs) as avg_bw_lbs,
                AVG(body_weight_kg) as avg_bw_kg,
                MAX(bw_multiple) as best_bw_multiple
            FROM (
                SELECT
                    strftime('%Y-%m', h.date/1000, 'unixepoch') as month,
                    MAX(he.weightlb) as max_lift_lbs,
                    MAX(he.weightkg) as max_lift_kg,
                    bw.weightlb as body_weight_lbs,
                    bw.weightkg as body_weight_kg,
                    ROUND(MAX(he.weightlb) / bw.weightlb, 2) as bw_multiple
                FROM history h
                JOIN history_exercises he ON h.id = he.history_id
                JOIN exercises e ON he.exercise_id = e.id
                LEFT JOIN body_weight bw ON date(h.date/1000, 'unixepoch') = date(bw.date/1000, 'unixepoch')
                WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
                AND he.reps > 0
                AND bw.weightlb IS NOT NULL
                GROUP BY h.id
            ) subq
            GROUP BY month
            ORDER BY month
        """, name_list)

        monthly_progression = []
        for row in cursor.fetchall():
            monthly_progression.append({
                'month': row['month'],
                'maxLiftLbs': round(row['max_lift_lbs'] or 0, 1),
                'maxLiftKg': round(row['max_lift_kg'] or 0, 1),
                'avgBwLbs': round(row['avg_bw_lbs'] or 0, 1),
                'avgBwKg': round(row['avg_bw_kg'] or 0, 1),
                'bwMultiple': row['best_bw_multiple'] or 0
            })

        # Get current BW multiple (most recent workout for this lift)
        cursor.execute(f"""
            SELECT
                date(h.date/1000, 'unixepoch') as workout_date,
                MAX(he.weightlb) as max_lift_lbs,
                MAX(he.weightkg) as max_lift_kg,
                bw.weightlb as body_weight_lbs,
                bw.weightkg as body_weight_kg,
                ROUND(MAX(he.weightlb) / bw.weightlb, 2) as bw_multiple
            FROM history h
            JOIN history_exercises he ON h.id = he.history_id
            JOIN exercises e ON he.exercise_id = e.id
            LEFT JOIN body_weight bw ON date(h.date/1000, 'unixepoch') = date(bw.date/1000, 'unixepoch')
            WHERE LOWER(e.exercise_name) IN ({','.join(['LOWER(?)'] * len(name_list))})
            AND he.reps > 0
            AND bw.weightlb IS NOT NULL
            GROUP BY h.id
            ORDER BY h.date DESC
            LIMIT 1
        """, name_list)

        current_row = cursor.fetchone()

        relative_strength[canonical_name] = {
            'best': {
                'date': best_row['workout_date'] if best_row else None,
                'liftLbs': round(best_row['max_lift_lbs'], 1) if best_row else None,
                'liftKg': round(best_row['max_lift_kg'], 1) if best_row else None,
                'bodyWeightLbs': round(best_row['body_weight_lbs'], 1) if best_row else None,
                'bodyWeightKg': round(best_row['body_weight_kg'], 1) if best_row else None,
                'multiple': best_row['bw_multiple'] if best_row else None
            },
            'current': {
                'date': current_row['workout_date'] if current_row else None,
                'liftLbs': round(current_row['max_lift_lbs'], 1) if current_row else None,
                'liftKg': round(current_row['max_lift_kg'], 1) if current_row else None,
                'bodyWeightLbs': round(current_row['body_weight_lbs'], 1) if current_row else None,
                'bodyWeightKg': round(current_row['body_weight_kg'], 1) if current_row else None,
                'multiple': current_row['bw_multiple'] if current_row else None
            },
            'monthlyProgression': monthly_progression
        }

    # Calculate combined total BW multiple (S+B+D best multiples)
    squat_best = relative_strength.get('squat', {}).get('best', {}).get('multiple', 0) or 0
    bench_best = relative_strength.get('bench', {}).get('best', {}).get('multiple', 0) or 0
    deadlift_best = relative_strength.get('deadlift', {}).get('best', {}).get('multiple', 0) or 0
    total_multiple = round(squat_best + bench_best + deadlift_best, 2)

    relative_strength['totalMultiple'] = {
        'best': total_multiple,
        'squat': squat_best,
        'bench': bench_best,
        'deadlift': deadlift_best
    }

    # Standard benchmarks for reference
    relative_strength['benchmarks'] = {
        'squat': {'beginner': 1.0, 'intermediate': 1.5, 'advanced': 2.0, 'elite': 2.5},
        'bench': {'beginner': 0.75, 'intermediate': 1.0, 'advanced': 1.5, 'elite': 2.0},
        'deadlift': {'beginner': 1.25, 'intermediate': 1.75, 'advanced': 2.5, 'elite': 3.0},
        'ohp': {'beginner': 0.5, 'intermediate': 0.75, 'advanced': 1.0, 'elite': 1.25}
    }

    # Calculate Wilks scores
    # Get best e1RM for each lift to calculate best Wilks
    cursor.execute("""
        SELECT bw.weightkg as body_weight_kg
        FROM body_weight bw
        ORDER BY bw.date DESC
        LIMIT 1
    """)
    current_bw_row = cursor.fetchone()
    current_bw_kg = current_bw_row['body_weight_kg'] if current_bw_row else 0

    # Calculate current Wilks using current body weight and best e1RMs
    squat_best = relative_strength.get('squat', {}).get('best', {})
    bench_best = relative_strength.get('bench', {}).get('best', {})
    deadlift_best = relative_strength.get('deadlift', {}).get('best', {})

    # Get best lifts in kg for Wilks calculation
    squat_kg = squat_best.get('liftKg', 0) or 0
    bench_kg = bench_best.get('liftKg', 0) or 0
    deadlift_kg = deadlift_best.get('liftKg', 0) or 0

    best_total_kg = squat_kg + bench_kg + deadlift_kg

    # Use body weight from best lift dates if available, otherwise current
    best_bw_kg = squat_best.get('bodyWeightKg') or bench_best.get('bodyWeightKg') or deadlift_best.get('bodyWeightKg') or current_bw_kg

    best_wilks = calculate_wilks(best_total_kg, best_bw_kg)
    current_wilks = calculate_wilks(best_total_kg, current_bw_kg) if current_bw_kg > 0 else 0

    relative_strength['wilks'] = {
        'best': best_wilks,
        'current': current_wilks,
        'totalKg': round(best_total_kg, 1),
        'bodyWeightKg': round(best_bw_kg, 1),
        'currentBodyWeightKg': round(current_bw_kg, 1),
        # Wilks benchmarks for context
        'benchmarks': {
            'beginner': 200,
            'intermediate': 300,
            'advanced': 400,
            'elite': 450,
            'worldClass': 500
        }
    }

    return relative_strength

def parse_pt_seconds(duration_str):
    """Parse ISO 8601 duration 'PT{n}S' (or 'PT{n}M{m}S') to fractional minutes."""
    if not duration_str:
        return 0.0
    import re
    # Handle PTnS or PTnHnMnS variants; we only care about total seconds
    m = re.match(r'PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?', duration_str)
    if not m:
        return 0.0
    hours = float(m.group(1) or 0)
    minutes = float(m.group(2) or 0)
    seconds = float(m.group(3) or 0)
    total_seconds = hours * 3600 + minutes * 60 + seconds
    return total_seconds / 60.0


def get_polar_sessions(polar_dir):
    """
    Extract per-session aggregate data from Polar training-session JSON files.

    Returns a tuple of:
      - polar_calendar: dict keyed by date (YYYY-MM-DD) with aggregated polar data
      - polar_summary: dict with total stats
      - polar_monthly: list of monthly aggregate dicts
      - polar_notable: list of notable cardio events (for milestones/notableWorkouts)
    """
    import glob as glob_module

    pattern = os.path.join(polar_dir, 'training-session-*.json')
    files = sorted(glob_module.glob(pattern))

    # Per-session records keyed by date for aggregation
    by_date = {}  # date -> list of session dicts

    for filepath in files:
        with open(filepath, encoding='utf-8') as f:
            d = json.load(f)

        start_time = d.get('startTime', '')
        if not start_time:
            continue
        date_str = start_time[:10]  # YYYY-MM-DD

        avg_hr = d.get('averageHeartRate') or 0
        max_hr = d.get('maximumHeartRate') or 0
        kcal = d.get('kiloCalories') or 0
        duration_minutes = parse_pt_seconds(d.get('duration', ''))

        # Extract exercise-level fields
        exercises = d.get('exercises', [])
        ex = exercises[0] if exercises else {}
        min_hr = (ex.get('heartRate') or {}).get('min') or 0
        sport = ex.get('sport', '') or d.get('name', 'UNKNOWN')

        load_info = d.get('loadInformation') or ex.get('loadInformation') or {}
        cardio_load = load_info.get('cardioLoad') or None
        cardio_load_interp = load_info.get('cardioLoadInterpretation') or None

        phys = d.get('physicalInformationSnapshot') or {}
        vo2_max = phys.get('vo2Max') or None
        resting_hr = phys.get('restingHeartRate') or None
        weight_kg = phys.get('weight, kg') or None

        session = {
            'avgHr': avg_hr,
            'maxHr': max_hr,
            'minHr': min_hr,
            'durationMinutes': duration_minutes,
            'kiloCalories': kcal,
            'hasCalories': d.get('kiloCalories') is not None,
            'sport': sport,
            'cardioLoad': cardio_load,
            'cardioLoadInterpretation': cardio_load_interp,
            'vo2Max': vo2_max,
            'restingHeartRate': resting_hr,
            'weightKg': weight_kg,
        }
        by_date.setdefault(date_str, []).append(session)

    # Aggregate multi-session days
    polar_calendar = {}
    for date_str, sessions in sorted(by_date.items()):
        total_duration = sum(s['durationMinutes'] for s in sessions)
        total_kcal = sum(s['kiloCalories'] for s in sessions)

        # Weighted-average HR by duration
        if total_duration > 0:
            avg_hr = sum(s['avgHr'] * s['durationMinutes'] for s in sessions) / total_duration
        else:
            avg_hr = sessions[0]['avgHr'] if sessions else 0

        max_hr = max(s['maxHr'] for s in sessions)
        # Use minimum of non-zero minHR values
        non_zero_min = [s['minHr'] for s in sessions if s['minHr'] > 0]
        min_hr = min(non_zero_min) if non_zero_min else 0

        # Sum cardio load; skip None entries
        cardio_loads = [s['cardioLoad'] for s in sessions if s['cardioLoad'] is not None]
        total_cardio_load = sum(cardio_loads) if cardio_loads else None

        # Use the interpretation from the last session with a real value
        cardio_interp = None
        for s in reversed(sessions):
            if s['cardioLoadInterpretation'] and s['cardioLoadInterpretation'] != 'NOT_AVAILABLE':
                cardio_interp = s['cardioLoadInterpretation']
                break

        sports = ', '.join(dict.fromkeys(s['sport'] for s in sessions if s['sport']))

        polar_calendar[date_str] = {
            'avgHr': round(avg_hr, 1),
            'maxHr': max_hr,
            'minHr': min_hr,
            'durationMinutes': round(total_duration, 1),
            'kiloCalories': round(total_kcal, 1),
            'cardioLoad': round(total_cardio_load, 2) if total_cardio_load is not None else None,
            'cardioLoadInterpretation': cardio_interp,
            'sport': sports,
            'sessionCount': len(sessions),
        }

    # Build summary stats
    all_sessions_flat = [s for sessions in by_date.values() for s in sessions]
    total_kcal = sum(s['kiloCalories'] for s in all_sessions_flat)
    total_sessions = len(all_sessions_flat)
    calorie_sessions = sum(s['hasCalories'] for s in all_sessions_flat)
    avg_kcal = round(total_kcal / calorie_sessions, 1) if calorie_sessions else 0
    total_hr_minutes = sum(s['durationMinutes'] for s in all_sessions_flat if s['avgHr'] > 0)

    # Weighted-average HR across all sessions (by duration)
    hr_sessions = [s for s in all_sessions_flat if s['avgHr'] > 0 and s['durationMinutes'] > 0]
    overall_avg_hr = 0
    if hr_sessions:
        total_hr_x_dur = sum(s['avgHr'] * s['durationMinutes'] for s in hr_sessions)
        total_hr_dur = sum(s['durationMinutes'] for s in hr_sessions)
        overall_avg_hr = round(total_hr_x_dur / total_hr_dur) if total_hr_dur > 0 else 0

    polar_summary = {
        'totalCalories': round(total_kcal),
        'totalSessions': total_sessions,
        'calorieSessions': calorie_sessions,
        'hrSessions': len(hr_sessions),
        'avgCaloriesPerSession': avg_kcal,
        'totalHrMinutes': round(total_hr_minutes),
        'overallAvgHr': overall_avg_hr,
    }

    # Build monthly aggregates
    month_map = {}
    for date_str, sessions in by_date.items():
        month = date_str[:7]  # YYYY-MM
        for s in sessions:
            if month not in month_map:
                month_map[month] = {'hr_x_dur': 0.0, 'total_dur': 0.0, 'max_hrs': [], 'kcal': 0.0, 'cardio_loads': [], 'count': 0}
            m = month_map[month]
            m['hr_x_dur'] += s['avgHr'] * s['durationMinutes']
            m['total_dur'] += s['durationMinutes']
            m['max_hrs'].append(s['maxHr'])
            m['kcal'] += s['kiloCalories']
            if s['cardioLoad'] is not None:
                m['cardio_loads'].append(s['cardioLoad'])
            m['count'] += 1

    polar_monthly = []
    for month in sorted(month_map.keys()):
        m = month_map[month]
        avg_hr = round(m['hr_x_dur'] / m['total_dur'], 1) if m['total_dur'] > 0 else 0
        avg_max_hr = round(sum(m['max_hrs']) / len(m['max_hrs']), 1) if m['max_hrs'] else 0
        avg_cardio = round(sum(m['cardio_loads']) / len(m['cardio_loads']), 1) if m['cardio_loads'] else None
        polar_monthly.append({
            'month': month,
            'avgHr': avg_hr,
            'avgMaxHr': avg_max_hr,
            'totalCalories': round(m['kcal']),
            'sessions': m['count'],
            'avgCardioLoad': avg_cardio,
        })

    # Build notable cardio events
    polar_notable = []

    # Sort all days by calories for "highest calorie session"
    sorted_by_kcal = sorted(polar_calendar.items(), key=lambda x: x[1]['kiloCalories'], reverse=True)
    if sorted_by_kcal:
        top_date, top_day = sorted_by_kcal[0]
        polar_notable.append({
            'date': top_date,
            'reason': f"Highest calorie workout: {int(top_day['kiloCalories'])} kcal",
            'volumeLbs': 0,
            'volumeKg': 0,
            'details': top_day['sport'],
            'category': 'cardio',
        })

    # First 1000+ kcal session
    running_kcal = 0.0
    kcal_milestones = [100000, 250000, 500000]
    milestone_idx = 0
    first_1000_kcal_date = None
    for date_str in sorted(polar_calendar.keys()):
        day = polar_calendar[date_str]
        running_kcal += day['kiloCalories']
        if first_1000_kcal_date is None and day['kiloCalories'] >= 1000:
            first_1000_kcal_date = date_str
        while milestone_idx < len(kcal_milestones) and running_kcal >= kcal_milestones[milestone_idx]:
            polar_notable.append({
                'date': date_str,
                'reason': f"{kcal_milestones[milestone_idx]:,} total kcal burned",
                'volumeLbs': 0,
                'volumeKg': 0,
                'details': 'Cardio milestone',
                'category': 'cardio',
            })
            milestone_idx += 1

    if first_1000_kcal_date:
        polar_notable.append({
            'date': first_1000_kcal_date,
            'reason': 'First 1,000+ kcal session',
            'volumeLbs': 0,
            'volumeKg': 0,
            'details': polar_calendar[first_1000_kcal_date]['sport'],
            'category': 'cardio',
        })

    return polar_calendar, polar_summary, polar_monthly, polar_notable


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(description='Extract training data from SQLite DB and produce training_data.json')
    parser.add_argument('-d', '--db', dest='db_path', default=DB_PATH, help='Path to SQLite database file')
    parser.add_argument('-o', '--out', dest='output_path', default=OUTPUT_PATH, help='Output JSON path')
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')
    parser.add_argument('--polar-dir', help='Replace Polar history with a complete extracted Polar session export')
    args = parser.parse_args()

    if args.verbose:
        print(f"Connecting to database at {args.db_path}...")
    conn = connect_db(args.db_path)

    print("Extracting summary statistics...")
    summary = get_summary_stats(conn)

    print("Calculating volume time series...")
    volume_time_series = get_volume_time_series(conn)

    print("Generating workout calendar...")
    workout_calendar = get_workout_calendar(conn)

    print("Analyzing exercise progress...")
    exercise_progress = get_exercise_progress(conn)

    print("Calculating Big 3 estimated 1RM progression...")
    big_three_e1rm = get_big_three_e1rm(conn)

    print("Extracting Big 3 volume history...")
    big_three_volume = get_big_three_volume(conn)

    print("Getting program history...")
    programs = get_programs(conn)

    print("Analyzing workout patterns...")
    workouts_by_day = get_workouts_by_day_of_week(conn)

    print("Finding notable workouts...")
    notable_workouts = get_notable_workouts(conn)

    print("Calculating milestones...")
    milestones = get_milestones(conn, summary)

    print("Extracting Polar heart rate data...")
    if args.polar_dir:
        polar_calendar, polar_summary, polar_monthly, polar_notable = get_polar_sessions(args.polar_dir)
        if not polar_summary['totalSessions']:
            parser.error('--polar-dir contains no usable training sessions; no output written')
    else:
        # A lifting-only export must not replace the independently recorded Polar history.
        with open(args.output_path if os.path.isfile(args.output_path) else OUTPUT_PATH, encoding='utf-8') as f:
            previous = json.load(f)
        polar_calendar = {day: entry['polar'] for day, entry in previous['workoutCalendar'].items() if 'polar' in entry}
        polar_summary = previous['polarSummary']
        polar_monthly = previous['polarMonthly']
        polar_notable = [event for event in previous['notableWorkouts'] if event.get('category') == 'cardio']

    # Merge Polar data into workout_calendar (overlay polar key, add cardio-only days)
    for date_str, polar_day in polar_calendar.items():
        if date_str in workout_calendar:
            workout_calendar[date_str]['polar'] = polar_day
        else:
            # Cardio-only day — create a stub entry
            workout_calendar[date_str] = {
                'count': 0,
                'volumeLbs': 0,
                'volumeKg': 0,
                'polar': polar_day,
            }

    # Merge polar notable events into existing lists
    notable_workouts.extend(polar_notable)
    notable_workouts.sort(key=lambda x: x['date'], reverse=True)
    milestones.extend([
        {'date': n['date'], 'milestone': n['reason'], 'volumeLbs': 0, 'volumeKg': 0}
        for n in polar_notable if 'kcal' in n['reason'] and 'Highest' not in n['reason']
    ])
    milestones.sort(key=lambda x: x['date'])

    print("Calculating plate milestones...")
    plate_milestones = get_plate_milestones(conn)

    print("Calculating powerlifting totals...")
    powerlifting_totals = get_powerlifting_totals(conn)

    print("Extracting all-time PRs...")
    all_time_prs = get_all_time_prs(conn)

    print("Calculating days since last PR...")
    days_since_last_pr = get_days_since_last_pr(conn)

    print("Calculating bar travel statistics...")
    bar_travel_stats = get_bar_travel_stats(conn)

    print("Extracting body weight data...")
    body_weight_data = get_body_weight_data(conn)

    print("Calculating relative strength metrics...")
    relative_strength = get_relative_strength(conn)

    # Compile all data
    data = {
        'summary': summary,
        'volumeTimeSeries': volume_time_series,
        'workoutCalendar': workout_calendar,
        'exerciseProgress': exercise_progress,
        'bigThreeE1RM': big_three_e1rm,
        'bigThreeVolume': big_three_volume,
        'programs': programs,
        'workoutsByDayOfWeek': workouts_by_day,
        'notableWorkouts': notable_workouts,
        'milestones': milestones,
        'plateMilestones': plate_milestones,
        'powerliftingTotals': {
            'current': powerlifting_totals['current'],
            'peak': powerlifting_totals['peak'],
            'clubMilestones': powerlifting_totals['clubMilestones']
        },
        'allTimePRs': all_time_prs,
        'daysSinceLastPR': days_since_last_pr,
        'barTravel': bar_travel_stats,
        'bodyWeight': body_weight_data,
        'relativeStrength': relative_strength,
        'polarSummary': polar_summary,
        'polarMonthly': polar_monthly,
    }

    output_path = args.output_path
    if args.verbose:
        print(f"Writing output to {output_path}...")
    with open(output_path, 'w') as f:
        json.dump(data, f, indent=2)

    # Write split files for performance optimization
    output_dir = os.path.dirname(output_path) or '.'

    # Core data (~80KB) - loaded immediately
    core_data = {
        'summary': summary,
        'allTimePRs': all_time_prs,
        'daysSinceLastPR': days_since_last_pr,
        'barTravel': bar_travel_stats,
        'powerliftingTotals': {
            'current': powerlifting_totals['current'],
            'peak': powerlifting_totals['peak'],
            'clubMilestones': powerlifting_totals['clubMilestones']
        },
        # Include only weekly, monthly, yearly volume data
        'volumeTimeSeries': {
            'weekly': volume_time_series['weekly'],
            'monthly': volume_time_series['monthly'],
            'yearly': volume_time_series['yearly']
        },
        'polarSummary': polar_summary,
    }

    core_path = os.path.join(output_dir, 'training_core.json')
    if args.verbose:
        print(f"Writing core data to {core_path}...")
    with open(core_path, 'w') as f:
        json.dump(core_data, f, indent=2)

    # Deferred data (~700KB) - lazy loaded on scroll
    deferred_data = {
        'volumeTimeSeriesDaily': volume_time_series.get('daily', []),
        'workoutCalendar': workout_calendar,
        'exerciseProgress': exercise_progress,
        'bigThreeE1RM': big_three_e1rm,
        'bigThreeVolume': big_three_volume,
        'programs': programs,
        'workoutsByDayOfWeek': workouts_by_day,
        'notableWorkouts': notable_workouts,
        'milestones': milestones,
        'plateMilestones': plate_milestones,
        'bodyWeight': body_weight_data,
        'relativeStrength': relative_strength,
        'polarMonthly': polar_monthly,
    }

    deferred_path = os.path.join(output_dir, 'training_deferred.json')
    if args.verbose:
        print(f"Writing deferred data to {deferred_path}...")
    with open(deferred_path, 'w') as f:
        json.dump(deferred_data, f, indent=2)

    if args.verbose:
        print(f"Successfully generated {output_path}")
        print(f"Successfully generated {core_path}")
        print(f"Successfully generated {deferred_path}")
    print(f"\nSummary:")
    print(f"  - Total Workouts: {summary['totalWorkouts']}")
    print(f"  - Total Volume: {summary['totalVolumeLbs']:,.0f} lbs / {summary['totalVolumeKg']:,.0f} kg")
    print(f"  - Date Range: {summary['firstWorkout']} to {summary['lastWorkout']}")
    print(f"  - Unique Exercises: {len(exercise_progress)}")

    # Print powerlifting total info
    if powerlifting_totals.get('current'):
        current = powerlifting_totals['current']
        print(f"  - Current Total: {current['totalLbs']:.0f} lbs (S:{current['squatE1rm']:.0f} B:{current['benchE1rm']:.0f} D:{current['deadliftE1rm']:.0f})")

    # Print bar travel info
    if bar_travel_stats:
        print(f"  - Total Bar Travel: {bar_travel_stats['total']['miles']:.1f} miles ({bar_travel_stats['landmarks']['everestClimbs']:.1f}× Mt. Everest)")

    # Print body weight and relative strength info
    if body_weight_data.get('current') and body_weight_data['current'].get('lbs'):
        print(f"  - Current Body Weight: {body_weight_data['current']['lbs']} lbs / {body_weight_data['current']['kg']} kg")
    if relative_strength.get('totalMultiple'):
        tm = relative_strength['totalMultiple']
        print(f"  - Best BW Multiples: S:{tm['squat']}× B:{tm['bench']}× D:{tm['deadlift']}× (Total: {tm['best']}×)")
    if relative_strength.get('wilks'):
        print(f"  - Best Wilks Score: {relative_strength['wilks']['best']}")
    print(f"  - Polar Sessions: {polar_summary['totalSessions']} sessions, {polar_summary['totalCalories']:,} kcal total")

    conn.close()

if __name__ == '__main__':
    main()
