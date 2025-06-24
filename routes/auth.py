# smartbank/routes/auth.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.urls import url_parse
from smartbank.forms import RegistrationForm, LoginForm
from smartbank.models import User, UserRole
from smartbank.app import db
from smartbank.config import Config # To check for default admin creation

auth = Blueprint('auth', __name__)

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard')) # Redirect authenticated users
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            full_name=form.full_name.data,
            address=form.address.data,
            phone=form.phone.data
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Congratulations, you are now a registered user!', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', title='Register', form=form)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == UserRole.ADMIN:
            return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('user.dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        # Allow login by username or email
        user = User.query.filter((User.username == form.username.data) | (User.email == form.username.data)).first()

        # Check if the default admin user needs to be created
        if not user and form.username.data == Config.ADMIN_USERNAME:
             # Simple check to see if *any* admin exists
             admin_user_exists = User.query.filter_by(role=UserRole.ADMIN).first()
             if not admin_user_exists:
                # Create the default admin user
                admin_user = User(username=Config.ADMIN_USERNAME, email='admin@smartbank.com', full_name='SmartBank Admin', role=UserRole.ADMIN, kyc_verified=True)
                admin_user.set_password(Config.ADMIN_PASSWORD)
                db.session.add(admin_user)
                db.session.commit()
                flash('Default admin user created. Please login.', 'info')
                # Re-query the user after creation
                user = User.query.filter_by(username=Config.ADMIN_USERNAME).first()

        if user is None or not user.check_password(form.password.data):
            flash('Invalid username or password', 'danger')
            return redirect(url_for('auth.login'))

        login_user(user, remember=form.remember.data)
        next_page = request.args.get('next')
        if not next_page or url_parse(next_page).netloc != '':
            if user.role == UserRole.ADMIN:
                next_page = url_for('admin.dashboard')
            else:
                next_page = url_for('user.dashboard')
        return redirect(next_page)
    return render_template('auth/login.html', title='Login', form=form)

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('index'))

```
```python
