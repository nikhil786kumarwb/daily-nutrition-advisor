# Daily Nutrition Advisor and Health Analytics System (v2)

A Flask + SQLite web application that follows the project proposal: three-tier architecture, the ER diagram, analytics, PDF/CSV reports and an administrator. Version 2 adds a new design and **a picture for every recommended dish**.

## Run on Windows

```bat
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set SECRET_KEY=replace-with-a-long-random-secret
set ADMIN_EMAIL=admin@example.com
set ADMIN_PASSWORD=Use-A-Strong-Password
python app.py
```
Open http://127.0.0.1:5000. The database `nutrition.db` is created on first run, and the built-in dishes are added automatically. An older `nutrition.db` from version 1 keeps working: the new `foods` table is added to it.
Set `FLASK_DEBUG=1` only while developing.

## What is new in v2

| Area | Change |
|---|---|
| Look | New design with light and dark mode, large dish cards, a calorie ring, macro bar, BMI gauge and water glasses. Works on phones. |
| Pictures | 51 dishes, each with its own illustration (`static/img/food/<slug>.svg`). Your own photos can replace them (see below). |
| Meal plans | Dishes come from a `foods` table in SQLite. Each meal is matched to your calorie share, diet and goal, with a portion size ("1½ servings"), calories and protein, carbs and fats for that portion. |
| Server-side calculation | BMI, BMR (Mifflin-St Jeor), TDEE, calories, macros, water and meal selection run in Flask (`nutrition_logic.py`, `POST /api/calculate`), as the proposal says. |
| Safety | Calorie targets never go below 1500 kcal (male) or 1200 kcal (female). Under-18 users get a notice. |
| Macros | Protein is based on body weight, fats on a share of calories, carbs fill the rest. |
| Admin | The administrator can add and remove dishes. |
| Security | Login rate limit, security headers (CSP), no debug mode by default. |
| AI assistant | The chat answers any question (nutrition, fitness, general) using your plan as context. Needs `GEMINI_API_KEY` (free) or `ANTHROPIC_API_KEY`. |
| Food photo scan | Take or choose a photo of a meal and get estimated calories, protein, carbs and fats, then add them to today's calories. Needs `GEMINI_API_KEY` (free) or `ANTHROPIC_API_KEY`. |
| Grocery list | One tap turns today, 3 days or the week of meals into a shopping list grouped by aisle. Tick items off, print it, copy it or send it on WhatsApp. |
| Streaks and badges | Logged-in users get a daily streak, a 7-day view and 9 badges, worked out from their saved logs. |
| Hindi and English | The हिंदी / English button translates the whole page, including dish names. The AI replies in Hindi when Hindi is selected. |
| Voice | The Mic button next to the assistant turns speech into a question (Chrome or Edge). |
| Tests | `python -m unittest discover -s tests -v` (38 tests). |

## Turning on the AI (chat and photo scan)

**Free option: Google Gemini**
1. Open https://aistudio.google.com and sign in with a Google account.
2. Click "Get API key" and create a key. A free tier is available, but its limits are small and Google changes them, so check the limits shown in AI Studio.
3. In the terminal, before `python app.py`:
   ```powershell
   $env:GEMINI_API_KEY="your-key-here"
   ```
4. Restart the app. The assistant box then says "AI is on".
5. If you see "model name was not found", open AI Studio, copy the name of a current Flash model, and set `$env:GEMINI_MODEL="that-name"`.

**Paid option: Anthropic Claude.** Create a key at https://console.anthropic.com and set `ANTHROPIC_API_KEY` the same way. If both keys are set, Gemini is used.

Without any key the website still works, and the assistant answers only basic nutrition questions. Never put a key in `app.js` or upload it to GitHub; it stays on the server. Chat and photo requests are limited per IP address. Photos are resized in the browser, sent to the AI only to be read, and are not stored. On Google's free tier, what you send may be used to improve their products, so do not send private photos or personal details. The camera needs `localhost` or HTTPS; on a phone the "Take a photo" button opens the camera app.

## Using your own food photos

1. Save a photo as `static/img/food/photos/<slug>.jpg` (`.png` or `.webp` also work). The slug is the file name of the drawing, for example `palak-paneer`.
2. Refresh the page. The photo replaces the drawing everywhere.

Use photos you took yourself or ones whose licence allows reuse (for example Unsplash or Pexels), and keep the credit in your report. To redraw the illustrations after editing `foods_data.py`, run `python tools/make_food_art.py`.

## Project files

```
app.py                Flask routes, database, reports, admin
nutrition_logic.py    formulas and meal selection (no Flask, easy to test)
ai_assistant.py       AI chat and food-photo analysis
grocery.py, achievements.py   shopping list and streak/badge logic
static/i18n.js        Hindi translations
DEPLOY.md             putting the website online (Render, PythonAnywhere)
foods_data.py         the 51 built-in dishes with nutrition values
tools/make_food_art.py  draws the dish pictures
templates/index.html, static/style.css, static/app.js   the website
tests/                automated tests
```

## Notes

- Nutrition values are estimates for a typical home serving. The app is for learning and planning, not medical advice.
- The "AI tip" uses the built-in rule-based engine unless `ANTHROPIC_API_KEY` is set (see `.env.example`). The meal plan itself is rule-based.
- Do not expose the development server to the public internet. For deployment use a production WSGI server, HTTPS and a strong `SECRET_KEY`.
