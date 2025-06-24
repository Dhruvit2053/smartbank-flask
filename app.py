# smartbank/app.py

import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_jwt_extended import JWTManager
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
jwt = JWTManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    jwt.init_app(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    # Import Blueprints
    from .routes.auth import auth
    from .routes.user import user
    from .routes.admin import admin
    from .routes.api import api

    # Register Blueprints
    app.register_blueprint(auth, url_prefix='/auth')
    app.register_blueprint(user, url_prefix='/user')
    app.register_blueprint(admin, url_prefix='/admin')
    app.register_blueprint(api, url_prefix='/api')

    # Basic root route
    @app.route('/')
    def index():
        return render_template('index.html')

    # Error Handlers (Basic)
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html'), 500

    return app

from flask import render_template # Import here to avoid circular dependency during create_app

# Helper for Flask-Login
from models import User
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Optional: Shell context for development
# from .models import User, Account, Transaction, Loan
# @app.shell_context_processor
# def make_shell_context():
#     return {'db': db, 'User': User, 'Account': Account, 'Transaction': Transaction, 'Loan': Loan}

# if __name__ == '__main__':
#     # This block is typically not used in production with a WSGI server
#     # but can be useful for simple development running
#     app = create_app()
#     with app.app_context():
#         db.create_all() # Create database tables
#     app.run(debug=True)