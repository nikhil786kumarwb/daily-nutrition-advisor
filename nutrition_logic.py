"""Pure calculation and meal-selection logic (no Flask, no database).

The Flask routes call these functions, so they are easy to test (see tests/test_logic.py).
Formulas: BMI = kg / m^2, BMR = Mifflin-St Jeor, TDEE = BMR x activity factor.
All values are educational estimates, not medical advice.
"""
import math

ACTIVITY_LEVELS = (1.2, 1.375, 1.55, 1.725)
GOALS = ('loss', 'maintain', 'gain')
DIETS = ('veg', 'nonveg', 'vegan')
GENDERS = ('male', 'female')

CALORIE_FLOOR = {'male': 1500, 'female': 1200}          # lowest daily target the app will ever suggest
PROTEIN_PER_KG = {'loss': 1.6, 'maintain': 1.2, 'gain': 1.6}   # grams of protein per kg of body weight
FAT_SHARE = {'loss': 0.30, 'maintain': 0.28, 'gain': 0.25}      # share of daily calories from fat
MEAL_SHARE = (('breakfast', 'b', 0.25), ('lunch', 'l', 0.35), ('snack', 's', 0.10), ('dinner', 'd', 0.30))
MEAL_LABEL = {'breakfast': 'Breakfast', 'lunch': 'Lunch', 'snack': 'Evening snack', 'dinner': 'Dinner'}
DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
DIET_ALLOWS = {'vegan': ('vegan',), 'veg': ('vegan', 'veg'), 'nonveg': ('vegan', 'veg', 'nonveg')}


class InputError(ValueError):
    pass


def clean_profile(d):
    """Validate a profile dict and return numbers/strings in the right types."""
    try:
        p = {'age': int(d['age']), 'height': float(d['height']), 'weight': float(d['weight']), 'activity': float(d['activity']),
             'gender': d['gender'], 'goal': d['goal'], 'diet': d['diet']}
    except (KeyError, TypeError, ValueError):
        raise InputError('Complete all fields with valid numbers.')
    if not 10 <= p['age'] <= 120 or not 100 <= p['height'] <= 250 or not 30 <= p['weight'] <= 300:
        raise InputError('Please check age (10-120), height (100-250 cm) and weight (30-300 kg).')
    if p['gender'] not in GENDERS or p['goal'] not in GOALS or p['diet'] not in DIETS or p['activity'] not in ACTIVITY_LEVELS:
        raise InputError('Invalid selection.')
    return p


def bmi_value(weight, height_cm):
    return weight / ((height_cm / 100) ** 2)


def bmi_category(bmi):
    if bmi < 18.5: return 'Underweight'
    if bmi < 25: return 'Normal weight'
    if bmi < 30: return 'Overweight'
    return 'Obese'


def bmi_pointer_percent(bmi):
    """Where the pointer sits on a gauge made of four equal zones."""
    if bmi < 18.5: pct = (max(bmi, 10) - 10) / 8.5 * 25
    elif bmi < 25: pct = 25 + (bmi - 18.5) / 6.5 * 25
    elif bmi < 30: pct = 50 + (bmi - 25) / 5 * 25
    else: pct = 75 + min(bmi - 30, 10) / 10 * 25
    return round(max(2, min(98, pct)), 1)


def bmr_value(weight, height_cm, age, gender):
    return 10 * weight + 6.25 * height_cm - 5 * age + (5 if gender == 'male' else -161)


def calorie_target(tdee, goal, gender):
    """Returns (calories, badge, floor_applied)."""
    delta, badge = {'loss': (-500, '500 kcal deficit'), 'gain': (400, '400 kcal surplus')}.get(goal, (0, 'Maintenance'))
    calories = round(tdee + delta)
    floor = CALORIE_FLOOR[gender]
    if calories < floor:
        return floor, f'Safe minimum ({floor} kcal)', True
    return calories, badge, False


def macro_targets(calories, goal, weight):
    """Protein from body weight (capped at 35% of calories), fats from a share of calories, carbs fill the rest."""
    protein = min(weight * PROTEIN_PER_KG[goal], 0.35 * calories / 4)
    fats = FAT_SHARE[goal] * calories / 9
    carbs = max(0.0, (calories - protein * 4 - fats * 9) / 4)
    pct = lambda g, k: round(g * k / calories * 100)
    return {'protein_g': round(protein), 'carbs_g': round(carbs), 'fats_g': round(fats),
            'protein_pct': pct(protein, 4), 'carbs_pct': pct(carbs, 4), 'fats_pct': pct(fats, 9)}


def water_target(weight):
    litres = weight * 35 / 1000
    return round(litres, 2), max(1, round(litres * 1000 / 250))


def healthy_range(weight, height_cm, goal):
    h = height_cm / 100
    lo, hi = 18.5 * h * h, 24.9 * h * h
    out = {'min_kg': round(lo, 1), 'max_kg': round(hi, 1), 'diff_kg': 0.0, 'position': 'inside', 'weeks': None}
    if weight > hi:
        out.update(diff_kg=round(weight - hi, 1), position='above', weeks=math.ceil((weight - hi) / 0.5) if goal == 'loss' else None)
    elif weight < lo:
        out.update(diff_kg=round(lo - weight, 1), position='below', weeks=math.ceil((lo - weight) / 0.35) if goal == 'gain' else None)
    return out


def portion_text(portion):
    whole, frac = int(portion), portion - int(portion)
    word = {0: '', .25: '¼', .5: '½', .75: '¾'}[round(frac * 4) / 4]
    if whole == 0:
        return f'{word} serving'
    return f'{whole}{word} serving' + ('' if whole == 1 and not word else 's')


def _score(food, target, goal):
    portion = target / food['calories']
    s = abs(math.log(max(portion, 0.05)))                       # closer to one normal serving is better
    density = food['protein_g'] * 4 / food['calories']
    if goal in ('loss', 'gain'):
        s -= 0.6 * density                                       # prefer protein-rich dishes for these goals
    return s


def ranked_foods(foods, diet, meal_letter, target, goal):
    """Foods that suit this diet and meal, best first. Dishes needing an extreme portion come last."""
    allowed = DIET_ALLOWS[diet]
    pool = [f for f in foods if f['diet'] in allowed and meal_letter in f['meals']]
    ok = [f for f in pool if 0.6 <= target / f['calories'] <= 1.8]
    rest = [f for f in pool if f not in ok]
    key = lambda f: (_score(f, target, goal), f['slug'])
    return sorted(ok, key=key) + sorted(rest, key=key)


def make_item(food, meal, target):
    portion = min(2.0, max(0.5, round(target / food['calories'] * 4) / 4))
    k = lambda v: round(v * portion)
    return {'meal': meal, 'label': MEAL_LABEL[meal], 'slug': food['slug'], 'name': food['name'], 'name_hi': food.get('name_hi'), 'portion': portion,
            'portion_text': portion_text(portion), 'calories': k(food['calories']), 'protein_g': k(food['protein_g']),
            'carbs_g': k(food['carbs_g']), 'fats_g': k(food['fats_g']), 'diet': food['diet']}


def pick_meal(foods, profile, calories, meal, offset=0, exclude=()):
    """Pick one dish for a meal. offset rotates through the best matches (used for the weekly plan)."""
    letter, share = next((l, s) for m, l, s in MEAL_SHARE if m == meal)
    target = calories * share
    ranked = ranked_foods(foods, profile['diet'], letter, target, profile['goal'])
    ranked = [f for f in ranked if f['slug'] not in exclude] or ranked
    if not ranked:
        return None
    top = ranked[:max(1, min(6, len(ranked)))]
    return make_item(top[offset % len(top)], meal, target)


def day_plan(foods, profile, calories, day=0):
    items = [pick_meal(foods, profile, calories, m, offset=day) for m, _, _ in MEAL_SHARE]
    return [i for i in items if i]


def plan_totals(items):
    return {k: sum(i[k] for i in items) for k in ('calories', 'protein_g', 'carbs_g', 'fats_g')}


def calculate(profile, foods, name=''):
    p = clean_profile(profile)
    bmi = bmi_value(p['weight'], p['height'])
    bmr = bmr_value(p['weight'], p['height'], p['age'], p['gender'])
    tdee = bmr * p['activity']
    calories, badge, floored = calorie_target(tdee, p['goal'], p['gender'])
    litres, glasses = water_target(p['weight'])
    warnings = []
    if floored:
        warnings.append(f'Your goal would put you below {CALORIE_FLOOR[p["gender"]]} kcal a day, so the plan stops at that safe minimum. Speak to a doctor or dietitian before eating less.')
    if p['age'] < 18:
        warnings.append('For anyone under 18 these numbers are only a rough guide. Please plan weight changes with a doctor or dietitian.')
    week = [{'day': DAYS[i], 'meals': day_plan(foods, p, calories, i)} for i in range(7)]
    return {
        'name': str(name or '')[:60], 'profile': p,
        'metrics': {'bmi': round(bmi, 1), 'bmi_category': bmi_category(bmi), 'bmi_pointer': bmi_pointer_percent(bmi), 'bmr': round(bmr),
                    'tdee': round(tdee), 'calories': calories, 'badge': badge, 'floor_applied': floored,
                    'macros': macro_targets(calories, p['goal'], p['weight']), 'water_litres': litres, 'glasses': glasses,
                    'healthy_range': healthy_range(p['weight'], p['height'], p['goal'])},
        'meals': week[0]['meals'], 'week': week, 'warnings': warnings,
        'totals': plan_totals(week[0]['meals']),
    }
