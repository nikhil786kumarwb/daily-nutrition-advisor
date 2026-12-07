"""Turns a list of planned dishes (with portions) into a shopping list, grouped by shop aisle."""
import math
from foods_data import CATEGORIES, INGREDIENTS, RECIPES


def _tidy(qty, unit):
    """Round to quantities a person can actually buy and pick a friendly unit."""
    if unit == 'pcs':
        return math.ceil(qty - 1e-9), 'pcs'
    if unit == 'g':
        qty = round(qty / 5) * 5 if qty < 100 else round(qty / 10) * 10
        return (round(qty / 1000, 2), 'kg') if qty >= 1000 else (max(qty, 5), 'g')
    qty = round(qty / 5) * 5 if qty < 100 else round(qty / 10) * 10
    return (round(qty / 1000, 2), 'L') if qty >= 1000 else (max(qty, 5), 'ml')


def build(items):
    """items: [{'slug': 'thali', 'portion': 1.25}, ...]  ->  {'categories': [...], 'skipped': [slugs without a recipe]}"""
    totals, skipped = {}, []
    for it in items[:60]:
        recipe = RECIPES.get(it.get('slug'))
        if not recipe:
            if it.get('slug') not in skipped:
                skipped.append(it.get('slug'))
            continue
        try:
            portion = max(0.25, min(float(it.get('portion', 1)), 3))
        except (TypeError, ValueError):
            portion = 1.0
        for key, qty in recipe.items():
            totals[key] = totals.get(key, 0) + qty * portion
    cats = []
    for cid, en, hi in CATEGORIES:
        rows = []
        for key, qty in totals.items():
            name_en, name_hi, cat, unit = INGREDIENTS[key]
            if cat == cid:
                q, u = _tidy(qty, unit)
                rows.append({'key': key, 'name': name_en, 'name_hi': name_hi, 'qty': q, 'unit': u})
        if rows:
            cats.append({'id': cid, 'name': en, 'name_hi': hi, 'items': sorted(rows, key=lambda r: r['name'])})
    return {'categories': cats, 'skipped': skipped}
