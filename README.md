# SmartBank — Flask Banking System

A full-stack banking web application built with **Flask**, **SQLAlchemy**, **Flask-Login**, **Flask-WTF (CSRF)**, and **JWT authentication**.

## Features
- User authentication and session management with CSRF protection
- JWT-authenticated API endpoints
- User dashboard, account operations, and KYC file uploads
- Admin management routes
- CSV and PDF statement export support

## Tech Stack
- **Backend:** Python, Flask, SQLAlchemy, Flask-Login, Flask-JWT-Extended, Flask-WTF
- **Database:** SQLite (configurable via `DATABASE_URL`)
- **Frontend:** HTML, CSS, JavaScript

## Getting Started

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Set SECRET_KEY, JWT_SECRET_KEY, and ADMIN_PASSWORD in .env
python app.py
```

## Security Notes
- Strong random values for `SECRET_KEY` and `JWT_SECRET_KEY` are generated ephemerally if unset in dev; always set persistent secrets via environment variables in production.
- Never commit `.env` or local SQLite database files.
