"""Streaks and badges, worked out from a user's saved daily logs (pure functions, easy to test)."""
import datetime as dt

FOOD_LOW, FOOD_HIGH = 0.85, 1.15   # eating within 85-115% of the calorie target counts as on target


def _consecutive(days_sorted, today, grace=True):
    """Length of the run of consecutive dates ending today (or yesterday when today is not done yet)."""
    s = set(days_sorted)
    d = today if today in s else (today - dt.timedelta(days=1) if grace else today)
    n = 0
    while d in s:
        n += 1; d -= dt.timedelta(days=1)
    return n


def _best_run(days_sorted):
    best = run = 0
    prev = None
    for d in days_sorted:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best, prev = max(best, run), d
    return best


def compute(logs, plans, weight_count, today):
    """logs: {date: {'kcal', 'glasses', 'meals'}}, plans: {date: {'target', 'glasses'}}, dates are datetime.date."""
    plan_dates = sorted(plans)

    def plan_for(d):
        before = [p for p in plan_dates if p <= d]
        if before:
            return plans[before[-1]]
        return plans[plan_dates[0]] if plan_dates else None   # logs older than the first saved plan use that plan's targets

    logged, water_days, on_target, perfect = [], [], [], []
    for d, l in sorted(logs.items()):
        if (l['kcal'] or 0) <= 0 and (l['glasses'] or 0) <= 0:
            continue
        logged.append(d)
        p = plan_for(d)
        water_ok = bool(p and l['glasses'] >= p['glasses'])
        food_ok = bool(p and p['target'] and FOOD_LOW <= l['kcal'] / p['target'] <= FOOD_HIGH)
        if water_ok: water_days.append(d)
        if food_ok: on_target.append(d)
        if water_ok and set('blsd') <= set(l['meals'] or ''): perfect.append(d)

    streak, best = _consecutive(logged, today), _best_run(logged)
    water_best = _best_run(water_days)
    week = []
    for i in range(6, -1, -1):
        d = today - dt.timedelta(days=i)
        state = 'none'
        if d in logged:
            state = 'full' if (d in water_days and d in on_target) else 'partial'
        week.append({'date': d.isoformat(), 'state': state})
    last7_on_target = sum(1 for i in range(7) if (today - dt.timedelta(days=i)) in on_target)

    badges = [
        ('first_plan', 'First plan', 'Save your first meal plan.', bool(plans)),
        ('streak_3', '3-day streak', 'Log your food or water 3 days in a row.', best >= 3),
        ('streak_7', 'Week warrior', 'Log 7 days in a row.', best >= 7),
        ('streak_14', 'Habit builder', 'Log 14 days in a row.', best >= 14),
        ('hydration', 'Hydration hero', 'Reach your water goal 3 days in a row.', water_best >= 3),
        ('perfect_day', 'Perfect day', 'Eat all four meals and reach your water goal in one day.', bool(perfect)),
        ('on_target_week', 'On target', 'Stay within your calorie target on 5 of the last 7 days.', last7_on_target >= 5),
        ('weigh_in', 'Weigh-in regular', 'Save your weight 3 times.', weight_count >= 3),
        ('thirty_days', '30 days logged', 'Log 30 different days.', len(logged) >= 30),
    ]
    return {'streak': streak, 'best_streak': best, 'days_logged': len(logged), 'water_streak_best': water_best, 'week': week,
            'badges': [{'id': i, 'name': n, 'desc': d, 'earned': e} for i, n, d, e in badges],
            'earned_count': sum(1 for b in badges if b[3])}
