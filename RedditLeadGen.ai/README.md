# RedditLeadGen.ai

Turn Reddit discussions into qualified B2B leads and partnerships. This application monitors subreddits, extracts relevant conversations, and uses AI (Groq) to identify B2B opportunities and draft hyper-personalized engagement messages.

## Features

- **Automated Lead Generation:** Monitors targeted subreddits for relevant keywords and intent.
- **AI-Powered Scoring:** Uses Groq to evaluate the B2B fit and sentiment of Reddit posts.
- **Draft Replies:** Generates context-aware, personalized replies.
- **Mock Data Fallback:** Works fully end-to-end with generated mock data even without a Reddit API key.

## Tech Stack

- **Backend:** Flask, SQLAlchemy, Celery (Optional for background tasks)
- **Frontend:** Tailwind CSS, Jinja2 Templates
- **AI Integrations:** Groq
- **Database:** SQLite (local dev) / PostgreSQL (production)
- **Cache/Queue:** Redis

## Local Setup

### 1. Requirements
Ensure you have Python 3.9+ and Redis installed on your local machine.
If you're using Ubuntu/Debian: `sudo apt-get install redis-server && sudo service redis-server start`

### 2. Environment Configuration
Copy the sample environment file:
```bash
cp .env.example .env
```
Edit `.env` and fill in your keys:
- `GROQ_KEY` is required for AI-generated responses.
- `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` (optional). If omitted, the app will generate realistic mock leads to demonstrate the UI. You can get Reddit API credentials from [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps).

### 3. Install Dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Initialize Database
Initialize the SQLite database with the provided script:
```bash
python scripts/init_db.py
```

### 5. Run the Application
Start the Flask development server:
```bash
python run.py
```
Visit `http://localhost:5000` in your browser.

## Deployment Guide (Docker)

To deploy the application in a production-like environment with Redis and PostgreSQL, we provide a `docker-compose.yml` file.

1. Ensure Docker and Docker Compose are installed.
2. Edit your `.env` file with production secrets. Ensure you set a strong `SECRET_KEY`.
3. Build and start the containers:
```bash
docker-compose up --build -d
```
This will start the web application (Gunicorn), a Celery worker, Redis, and a Postgres database.

## Architecture & Code Structure
- `app/` - Core application logic, Blueprints (`auth`, `api`, `routes`), Models.
- `app/utils/lead_generator.py` - Core logic switching between mock leads and live PRAW Reddit scraping.
- `scripts/produce.py` - CLI script that can generate standalone markdown/HTML analysis reports.
- `templates/` - HTML templates using Tailwind CSS via CDN.

## License
MIT License.
