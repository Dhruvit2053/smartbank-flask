# smartbank/config.py

import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess-this-super-secure-key'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'smartbank.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # JWT Configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'super-secret-jwt-key-change-this'
    # JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1) # Example for token expiration
    # JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30) # Example for refresh token expiration

    # Admin User (Simple approach for initial setup)
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME') or 'admin'
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD') or 'admin_password' # CHANGE THIS IN PRODUCTION

    # File Uploads (for KYC)
    UPLOAD_FOLDER = os.path.join(basedir, 'static/uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'} # Example allowed extensions

    # Export configuration
    CSV_FOLDER = os.path.join(basedir, 'static/exports/csv')
    PDF_FOLDER = os.path.join(basedir, 'static/exports/pdf')
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(CSV_FOLDER, exist_ok=True)
    os.makedirs(PDF_FOLDER, exist_ok=True)
