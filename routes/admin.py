# smartbank/routes/admin.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from sqlalchemy import or_
from smartbank.models import User, Account, Loan, LoanStatus, UserRole, AccountType, Transaction, TransactionType
from smartbank.app import db
from smartbank.forms import VerifyKYCForm, LoanApprovalForm
from datetime import datetime
import uuid

admin = Blueprint('admin', __name__)

# Helper decorator for admin required
def admin_required(func):
    @login_required
    def decorated_view(*args, **kwargs):
        if current_user.role != UserRole.ADMIN:
            flash('Admin access required.', 'danger')
            return redirect(url_for('index')) # Redirect to index or login
        return func(*args, **kwargs)
    decorated_view.__name__ = func.__name__ # Preserve original function name
    return decorated_view


@admin.route('/dashboard')
@admin_required
def dashboard():
    user_count = User.query.count()
    total_balance = db.session.query(db.func.sum(Account.balance)).scalar() or 0.00
    pending_loans_count = Loan.query.filter_by(status=LoanStatus.PENDING).count()
    unverified_kyc_count = User.query.filter_by(kyc_verified=False).filter(User.kyc_filename.isnot(None)).count()

    # Basic recent activities (e.g., recent transactions or new users)
    recent_transactions = Transaction.query.order_by(Transaction.timestamp.desc()).limit(10).all()
    recent_users = User.query.order_by(User.date_joined.desc()).limit(5).all()


    return render_template('admin/dashboard.html',
                           title='Admin Dashboard',
                           user_count=user_count,
                           total_balance=total_balance,
                           pending_loans_count=pending_loans_count,
                           unverified_kyc_count=unverified_kyc_count,
                           recent_transactions=recent_transactions,
                           recent_users=recent_users
                           )

@admin.route('/users')
@admin_required
def user_list():
    # Basic search functionality
    search_term = request.args.get('search')
    query = User.query.order_by(User.date_joined.desc())

    if search_term:
        query = query.filter(or_(
            User.username.contains(search_term),
            User.email.contains(search_term),
            User.full_name.contains(search_term)
        ))

    users = query.all()
    return render_template('admin/user_list.html', title='Manage Users', users=users, search_term=search_term)

@admin.route('/user/<int:user_id>')
@admin_required
def view_user(user_id):
    user = User.query.get_or_404(user_id)
    accounts = user.accounts.all()
    loans = user.loans.all()
    # Get transactions related to this user's accounts
    account_ids = [acc.id for acc in accounts]
    transactions = Transaction.query.filter(
        (Transaction.from_account_id.in_(account_ids)) | (Transaction.to_account_id.in_(account_ids))
    ).order_by(Transaction.timestamp.desc()).limit(20).all()

    return render_template('admin/view_user.html', title=f'User Details: {user.username}', user=user, accounts=accounts, loans=loans, transactions=transactions)


@admin.route('/kyc-verification')
@admin_required
def kyc_verification():
    # Users with KYC file uploaded but not yet verified
    users_to_verify = User.query.filter(User.kyc_filename.isnot(None), User.kyc_verified == False).all()
    return render_template('admin/verify_kyc.html', title='KYC Verification', users_to_verify=users_to_verify)

@admin.route('/kyc-verification/<int:user_id>', methods=['GET', 'POST'])
@admin_required
def process_kyc(user_id):
    user = User.query.get_or_404(user_id)
    if not user.kyc_filename or user.kyc_verified:
        flash('No pending KYC for this user or already verified.', 'info')
        return redirect(url_for('admin.kyc_verification'))

    form = VerifyKYCForm()
    if form.validate_on_submit():
        user.kyc_verified = form.verify.data
        db.session.commit()
        flash(f'KYC status for {user.username} updated.', 'success')
        return redirect(url_for('admin.kyc_verification'))

    return render_template('admin/process_kyc.html', title=f'Process KYC for {user.username}', user=user, form=form)

# Helper route to view the uploaded KYC file (assuming it's in static)
# This exposes files and needs careful security consideration in production
from smartbank.config import Config # Import Config again if not already imported at top
@admin.route('/view-kyc-doc/<filename>')
@admin_required
def view_kyc_doc(filename):
     # Basic security: Prevent directory traversal and ensure file is in the uploads folder
     # More robust checks needed in production (e.g., verify filename format, ensure it belongs to a user)
    try:
        # Ensure the filename requested actually exists in the DB for some user
        user_with_kyc = User.query.filter_by(kyc_filename=filename).first()
        if user_with_kyc:
             return send_from_directory(Config.UPLOAD_FOLDER, filename)
        else:
            flash('KYC document not found or not linked to a user.', 'danger')
            return redirect(url_for('admin.kyc_verification'))

    except FileNotFoundError:
        flash('KYC document file not found on the server.', 'danger')
        return redirect(url_for('admin.kyc_verification'))


@admin.route('/loan-requests')
@admin_required
def loan_requests():
    # Filter for pending loan requests
    pending_loans = Loan.query.filter_by(status=LoanStatus.PENDING).order_by(Loan.application_date.asc()).all()
    return render_template('admin/loan_requests.html', title='Loan Requests', pending_loans=pending_loans)

@admin.route('/loan-requests/<int:loan_id>', methods=['GET', 'POST'])
@admin_required
def process_loan(loan_id):
    loan = Loan.query.get_or_404(loan_id)
    if loan.status != LoanStatus.PENDING:
        flash(f'Loan application is already {loan.status.value}.', 'info')
        return redirect(url_for('admin.loan_requests'))

    form = LoanApprovalForm()

    if form.validate_on_submit():
        new_status = LoanStatus[form.status.data]

        loan.status = new_status
        loan.approval_date = datetime.utcnow()

        if new_status == LoanStatus.APPROVED:
             loan.amount_approved = form.amount_approved.data if form.amount_approved.data is not None else loan.amount_requested # Approve full amount if not specified
             loan.interest_rate = form.interest_rate.data
             loan.term_months = form.term_months.data

             # Optional: Create a loan account here if needed, or wait for disbursement
             # loan_account_type = AccountType.HOME_LOAN # Example
             # loan_account_number = f"LOAN_{loan.id}_{str(uuid.uuid4().int)[:8]}"
             # loan_account = Account(
             #     user_id=loan.user_id,
             #     account_number=loan_account_number,
             #     account_type=loan_account_type,
             #     balance=0.00, # Loan account starts at 0 or negative depending on model
             #     branch=loan.applicant.accounts.first().branch if loan.applicant.accounts.first() else 'Main Branch'
             # )
             # db.session.add(loan_account)
             # loan.linked_loan_account_id = loan_account.id # Add foreign key to Loan model

             flash(f'Loan application {loan.id} approved for {loan.applicant.username}.', 'success')

        elif new_status == LoanStatus.REJECTED:
             loan.amount_approved = None
             loan.interest_rate = None
             loan.term_months = None
             flash(f'Loan application {loan.id} rejected for {loan.applicant.username}.', 'info')

        # TODO: Implement Disbursement Action (e.g., a separate button/process after approval)
        # If status is APPROVED and then DISBURSED, perform balance update and transaction

        db.session.commit()
        return redirect(url_for('admin.loan_requests'))

    # Pre-populate form if loan details are available (e.g., suggested terms)
    if request.method == 'GET':
         form.amount_approved.data = loan.amount_requested
         # form.interest_rate.data = 5.0 # Example default
         # form.term_months.data = 60 # Example default

    return render_template('admin/process_loan.html', title=f'Process Loan {loan.id}', loan=loan, form=form)

@admin.route('/loan-disburse/<int:loan_id>')
@admin_required
def disburse_loan(loan_id):
    loan = Loan.query.get_or_404(loan_id)

    if loan.status != LoanStatus.APPROVED:
        flash(f'Loan must be in {LoanStatus.APPROVED.value} status to disburse.', 'warning')
        return redirect(url_for('admin.process_loan', loan_id=loan.id))

    if not loan.amount_approved:
         flash('Loan has no approved amount.', 'danger')
         return redirect(url_for('admin.process_loan', loan_id=loan.id))

    disbursement_account = Account.query.get(loan.disbursement_account_id)

    if not disbursement_account:
        flash('Disbursement account not found for this loan.', 'danger')
        return redirect(url_for('admin.process_loan', loan_id=loan.id))

    try:
        # Credit the approved amount to the disbursement account
        disbursement_account.balance += loan.amount_approved

        # Record transaction
        transaction_id = str(uuid.uuid4())
        disbursement_txn = Transaction(
            transaction_id=transaction_id,
            from_account_id=None, # No source account within the system for initial disbursement
            to_account_id=disbursement_account.id,
            amount=loan.amount_approved,
            transaction_type=TransactionType.LOAN_DISBURSEMENT,
            description=f"Loan Disbursement (Loan ID: {loan.id})"
        )
        db.session.add(disbursement_txn)

        # Update loan status
        loan.status = LoanStatus.DISBURSED
        db.session.commit()

        flash(f'Loan {loan.id} successfully disbursed to {disbursement_account.account_number}.', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'An error occurred during loan disbursement: {str(e)}', 'danger')
        print(f"Loan Disbursement Error: {e}")


    return redirect(url_for('admin.process_loan', loan_id=loan.id))


# Placeholder routes for Cheque and ATM management
@admin.route('/cheque-processing')
@admin_required
def cheque_processing():
     flash('Cheque Processing feature is a placeholder.', 'info')
     # In a real app: Fetch pending cheques, offer options to clear/bounce
     pending_cheques = [] # Replace with query
     return render_template('admin/cheque_processing.html', title='Cheque Processing', pending_cheques=pending_cheques)

@admin.route('/atm-requests')
@admin_required
def atm_requests():
    flash('ATM Card Requests feature is a placeholder.', 'info')
    # In a real app: Fetch pending ATM card requests, offer options to issue/reject
    pending_requests = [] # Replace with query
    return render_template('admin/atm_requests.html', title='ATM Card Requests', pending_requests=pending_requests)
```
```python
