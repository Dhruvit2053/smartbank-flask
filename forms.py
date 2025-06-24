
# smartbank/forms.py

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, SubmitField, BooleanField, SelectField, DecimalField, TextAreaField, IntegerField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, Optional, NumberRange
from .models import User, AccountType, LoanStatus

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=64)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    full_name = StringField('Full Name', validators=[DataRequired(), Length(max=128)])
    address = TextAreaField('Address', validators=[Optional()])
    phone = StringField('Phone Number', validators=[Optional(), Length(max=20)])
    submit = SubmitField('Sign Up')

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('That username is taken. Please choose a different one.')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('That email is taken. Please choose a different one.')

class LoginForm(FlaskForm):
    username = StringField('Username or Email', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')

class CreateAccountForm(FlaskForm):
    account_type = SelectField('Account Type', choices=[(acc_type.name, acc_type.value) for acc_type in AccountType], validators=[DataRequired()])
    branch = StringField('Branch', validators=[Optional(), Length(max=50)]) # Could be a SelectField from DB later
    submit = SubmitField('Create Account')

class TransferForm(FlaskForm):
    from_account = SelectField('From Account', choices=[], coerce=int, validators=[DataRequired()])
    to_account_number = StringField('To Account Number', validators=[DataRequired(), Length(min=10, max=20)]) # Assuming a fixed length or range
    amount = DecimalField('Amount', validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    description = StringField('Description', validators=[Optional(), Length(max=256)])
    submit = SubmitField('Transfer')

class LoanApplicationForm(FlaskForm):
    loan_type = SelectField('Loan Type', choices=[('Home Loan', 'Home Loan'), ('Farmer Loan', 'Farmer Loan'), ('Gold Loan', 'Gold Loan')], validators=[DataRequired()]) # Subset of AccountType for simplicity
    amount_requested = DecimalField('Amount Requested', validators=[DataRequired(), NumberRange(min=1000.00)], places=2)
    term_months = IntegerField('Loan Term (Months)', validators=[DataRequired(), NumberRange(min=1, max=360)])
    disbursement_account = SelectField('Disbursement Account', choices=[], coerce=int, validators=[DataRequired()])
    submit = SubmitField('Apply for Loan')

class KYCUploadForm(FlaskForm):
    kyc_file = FileField('Upload KYC Document (PDF, JPG, PNG)', validators=[
        FileAllowed(['pdf', 'png', 'jpg', 'jpeg'], 'Images and PDFs only!'),
        DataRequired()
    ])
    submit = SubmitField('Upload')

# Admin Forms
class VerifyKYCForm(FlaskForm):
    verify = BooleanField('Verify KYC')
    submit = SubmitField('Update KYC Status')

class LoanApprovalForm(FlaskForm):
    status = SelectField('Status', choices=[(status.name, status.value) for status in LoanStatus if status != LoanStatus.PENDING], validators=[DataRequired()])
    amount_approved = DecimalField('Amount Approved', validators=[Optional(), NumberRange(min=0.00)], places=2)
    interest_rate = DecimalField('Interest Rate (%)', validators=[Optional(), NumberRange(min=0.0)], places=2)
    term_months = IntegerField('Loan Term (Months)', validators=[Optional(), NumberRange(min=1)])
    submit = SubmitField('Update Loan Status')
