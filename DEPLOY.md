# Putting the website online

An online link lets your teacher open the project on their own phone. Pick one option.

## Option A: Render (the AI works, but data is not kept)

Good for a demo. On the free plan the SQLite file is wiped whenever the site restarts, so accounts and logs disappear. The site also sleeps after a while and takes about a minute to wake up.

1. Create a free account at https://github.com and upload this project folder as a new repository (do not upload `.venv`, `nutrition.db` or any file with a key in it; `.gitignore` already skips them).
2. Create a free account at https://render.com and choose New > Blueprint (or New > Web Service) and select your repository.
3. If you use a Web Service, set: Build command `pip install -r requirements.txt`, Start command `gunicorn app:app --workers 2`.
4. Add these environment variables: `SECRET_KEY` (long random text), `HTTPS` = `1`, `BEHIND_PROXY` = `1`, `GEMINI_API_KEY` (your free key), and optionally `ADMIN_EMAIL` and `ADMIN_PASSWORD`.
5. Deploy. Render gives you an address like `https://your-name.onrender.com`.

## Option B: PythonAnywhere (data is kept, but the free plan may block the AI)

Good if you want accounts to stay. The free plan only allows outgoing requests to sites on its allowlist (https://www.pythonanywhere.com/whitelist/). Check whether Google's Gemini address appears there. If it does not, the website works fully but the AI chat and photo scan will show an error; a paid PythonAnywhere account removes that limit.

1. Create a free account at https://www.pythonanywhere.com.
2. Open a Bash console and run:
   ```bash
   git clone https://github.com/YOUR-NAME/YOUR-REPO.git
   cd YOUR-REPO
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
   (Or use the Files tab to upload the zip and unzip it.)
3. Go to the Web tab, click "Add a new web app", choose Manual configuration, and pick the newest Python.
4. Set "Virtualenv" to the `.venv` folder you made and "Source code" to the project folder.
5. Open the WSGI configuration file and replace its contents with:
   ```python
   import os, sys
   path = '/home/YOUR-USERNAME/YOUR-REPO'
   if path not in sys.path:
       sys.path.insert(0, path)
   os.environ['SECRET_KEY'] = 'long-random-text'
   os.environ['HTTPS'] = '1'
   os.environ['GEMINI_API_KEY'] = 'your-free-key'
   os.environ['ADMIN_EMAIL'] = 'admin@example.com'
   os.environ['ADMIN_PASSWORD'] = 'a-strong-password'
   from app import app as application
   ```
6. Click Reload on the Web tab. Your site is at `https://YOUR-USERNAME.pythonanywhere.com`.

## Before you share the link

- Keep keys only in the host's environment settings. Never put them in code or on GitHub.
- The AI features use your own free quota, and the limits are small. Tell your teacher not to spam it.
- Do not collect real personal data from strangers. This is a student project and has not had a security review.
