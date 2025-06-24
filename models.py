# smartbank/models.py

from datetime import datetime
from enum import Enum
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db # Import db from app initialization

# Enum for Account Types
class AccountType(Enum):
    SAVINGS = 'Savings Account'
    CURRENT = 'Current Account'
    FIXED_DEPOSIT = 'Fixed Deposit'
    HOME_LOAN = 'Home Loan Account'
    FARMER_LOAN = 'Farmer Loan'
    GOLD_LOAN = 'Gold Loan'
    FOREX = 'Forex Account'

    def __str__(self):
        return self.value

# Enum for Transaction Types
class TransactionType(Enum):
    DEPOSIT = 'Deposit'
    WITHDRAWAL = 'Withdrawal'
    TRANSFER_SENT = 'Transfer Sent'
    TRANSFER_RECEIVED = 'Transfer Received'
    LOAN_DISBURSEMENT = 'Loan Disbursement'
    LOAN_REPAYMENT = 'Loan Repayment'
    INTEREST_CREDIT = 'Interest Credit'
    FEE_DEBIT = 'Fee Debit'

    def __str__(self):
        return self.value

# Enum for Loan Status
class LoanStatus(Enum):
    PENDING = 'Pending'
    APPROVED = 'Approved'
    REJECTED = 'Rejected'
    DISBURSED = 'Disbursed'
    CLOSED = 'Closed'

    def __str__(self):
        return self.value

# Enum for User Roles
class UserRole(Enum):
    USER = 'User'
    ADMIN = 'Admin'
    MANAGER = 'Manager' # Potential future roles
    CLERK = 'Clerk'   # Potential future roles

    def __str__(self):
        return self.value

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True, nullable=False)
    email = db.Column(db.String(120), index=True, unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(128), nullable=False)
    address = db.Column(db.String(256))
    phone = db.Column(db.String(20))
    date_joined = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.Enum(UserRole), default=UserRole.USER)
    kyc_filename = db.Column(db.String(256)) # Storing filename
    kyc_verified = db.Column(db.Boolean, default=False)

    accounts = db.relationship('Account', backref='owner', lazy='dynamic')
    loans = db.relationship('Loan', backref='applicant', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(20), unique=True, nullable=False) # Generate unique number
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    account_type = db.Column(db.Enum(AccountType), nullable=False)
    balance = db.Column(db.Numeric(10, 2), default=0.00, nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    branch = db.Column(db.String(50)) # e.g., 'Main Branch', 'Rural Branch'

    transactions_sent = db.relationship('Transaction', foreign_keys='Transaction.from_account_id', backref='from_account', lazy='dynamic')
    transactions_received = db.relationship('Transaction', foreign_keys='Transaction.to_account_id', backref='to_account', lazy='dynamic')

    def __repr__(self):
        return f'<Account {self.account_number} ({self.account_type.value}) for User {self.user_id}>'

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.String(36), unique=True, nullable=False) # UUID or similar
    from_account_id = db.Column(db.Integer, db.ForeignKey('account.id')) # Nullable for deposits/withdrawals
    to_account_id = db.Column(db.Integer, db.ForeignKey('account.id')) # Nullable for withdrawals
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    transaction_type = db.Column(db.Enum(TransactionType), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    description = db.Column(db.String(256))

    # Validation check: amount must be positive
    @staticmethod
    def validate_amount(amount):
        if amount <= 0:
            raise ValueError("Transaction amount must be positive.")

    def __repr__(self):
        return f'<Transaction {self.transaction_id}: {self.transaction_type.value} {self.amount} from {self.from_account_id} to {self.to_account_id}>'

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    loan_type = db.Column(db.String(50), nullable=False) # e.g., Home Loan, Farmer Loan, Gold Loan
    amount_requested = db.Column(db.Numeric(10, 2), nullable=False)
    amount_approved = db.Column(db.Numeric(10, 2)) # Null until approved
    interest_rate = db.Column(db.Numeric(5, 2))
    term_months = db.Column(db.Integer)
    application_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.Enum(LoanStatus), default=LoanStatus.PENDING, nullable=False)
    approval_date = db.Column(db.DateTime)
    disbursement_account_id = db.Column(db.Integer, db.ForeignKey('account.id')) # Account to disburse to

    disbursement_account = db.relationship('Account', backref='loans_disbursed')

    def __repr__(self):
        return f'<Loan {self.id} for User {self.user_id}: {self.loan_type} {self.amount_requested} ({self.status.value})>'

# Placeholder models for future features
class Cheque(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey('account.id'), nullable=False)
    cheque_number = db.Column(db.String(50), unique=True, nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payee_name = db.Column(db.String(128))
    date_issued = db.Column(db.DateTime, default=datetime.utcnow)
    date_cleared = db.Column(db.DateTime)
    status = db.Column(db.String(50)) # e.g., 'Pending', 'Cleared', 'Bounced'

class ATMCard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    card_number = db.Column(db.String(16), unique=True, nullable=False) # Encrypted in production
    expiry_date = db.Column(db.String(5)) # MM/YY
    cvv = db.Column(db.String(3)) # Encrypted in production
    pin_hash = db.Column(db.String(256)) # Hashed PIN
    issue_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50)) # e.g., 'Active', 'Blocked', 'Requested'
    account_id = db.Column(db.Integer, db.ForeignKey('account.id'), nullable=False) # Linked account

    def set_pin(self, pin):
        self.pin_hash = generate_password_hash(str(pin)) # Store PIN as string for hashing

    def check_pin(self, pin):
        return check_password_hash(self.pin_hash, str(pin))
