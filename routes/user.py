# smartbank/routes/user.py

import os
import uuid
import pandas as pd
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_from_directory
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from fpdf import FPDF
from smartbank.forms import CreateAccountForm, TransferForm, LoanApplicationForm, KYCUploadForm
from smartbank.models import User, Account, Transaction, AccountType, TransactionType, Loan, LoanStatus, UserRole
from smartbank.app import db
from smartbank.config import Config # Import Config for UPLOAD_FOLDER

user = Blueprint('user', __name__)

# Helper function to check if the file extension is allowed
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

@user.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != UserRole.USER: # Prevent admin from accessing user dashboard
         flash('You do not have permission to view this page.', 'danger')
         return redirect(url_for('admin.dashboard')) # Or appropriate admin page

    accounts = current_user.accounts.all()
    loans = current_user.loans.all()
    return render_template('user/dashboard.html', title='Dashboard', accounts=accounts, loans=loans)

@user.route('/account/create', methods=['GET', 'POST'])
@login_required
def create_account():
    if current_user.role != UserRole.USER:
         flash('You do not have permission to perform this action.', 'danger')
         return redirect(url_for('admin.dashboard'))

    form = CreateAccountForm()
    if form.validate_on_submit():
        # Generate a simple, unique account number (needs improvement for production)
        account_number = str(uuid.uuid4().int)[:12] # Use a portion of UUID
        # Ensure uniqueness (basic check, could loop or use DB constraints)
        while Account.query.filter_by(account_number=account_number).first():
             account_number = str(uuid.uuid4().int)[:12] # Regenerate if exists

        account = Account(
            user_id=current_user.id,
            account_number=account_number,
            account_type=AccountType[form.account_type.data],
            branch=form.branch.data if form.branch.data else 'Main Branch' # Default branch
        )
        db.session.add(account)
        db.session.commit()
        flash(f'{account.account_type.value} created successfully with account number {account_number}.', 'success')
        return redirect(url_for('user.dashboard'))
    return render_template('user/create_account.html', title='Create Account', form=form)

@user.route('/account/<int:account_id>')
@login_required
def account_details(account_id):
    if current_user.role != UserRole.USER:
         flash('You do not have permission to view this page.', 'danger')
         return redirect(url_for('admin.dashboard'))

    account = Account.query.get_or_404(account_id)
    if account.user_id != current_user.id:
        flash('You do not have access to this account.', 'danger')
        return redirect(url_for('user.dashboard'))

    # Get recent transactions for this account
    transactions = Transaction.query.filter(
        (Transaction.from_account_id == account_id) | (Transaction.to_account_id == account_id)
    ).order_by(Transaction.timestamp.desc()).limit(10).all()

    return render_template('user/account_details.html', title='Account Details', account=account, transactions=transactions)


@user.route('/transfer', methods=['GET', 'POST'])
@login_required
def transfer_money():
    if current_user.role != UserRole.USER:
         flash('You do not have permission to perform this action.', 'danger')
         return redirect(url_for('admin.dashboard'))

    form = TransferForm()
    # Populate the 'from_account' choices with the user's accounts
    form.from_account.choices = [(acc.id, f"{acc.account_number} ({acc.account_type.value}) - ${acc.balance:.2f}") for acc in current_user.accounts.all()]

    if form.validate_on_submit():
        from_account = Account.query.get(form.from_account.data)
        to_account = Account.query.filter_by(account_number=form.to_account_number.data).first()
        amount = form.amount.data

        # Basic Transfer Validations
        if not from_account or from_account.user_id != current_user.id:
            flash('Invalid "From" account selected.', 'danger')
            return redirect(url_for('user.transfer_money'))

        if not to_account:
            flash('Destination account not found.', 'danger')
            return redirect(url_for('user.transfer_money'))

        if from_account.id == to_account.id:
            flash('Cannot transfer money to the same account.', 'danger')
            return redirect(url_for('user.transfer_money'))

        if from_account.balance < amount:
            flash('Insufficient balance in the source account.', 'danger')
            return redirect(url_for('user.transfer_money'))

        # Perform the transfer
        try:
            # Deduct from sender
            from_account.balance -= amount
            # Add to receiver
            to_account.balance += amount

            # Record transactions
            transaction_id = str(uuid.uuid4())

            sent_txn = Transaction(
                transaction_id=transaction_id,
                from_account_id=from_account.id,
                to_account_id=to_account.id,
                amount=amount,
                transaction_type=TransactionType.TRANSFER_SENT,
                description=form.description.data or f"Transfer to {to_account.account_number}"
            )
            received_txn = Transaction(
                 transaction_id=transaction_id, # Use the same ID for linked transactions
                 from_account_id=from_account.id, # Keep track of sender account in receiver txn
                 to_account_id=to_account.id,
                 amount=amount,
                 transaction_type=TransactionType.TRANSFER_RECEIVED,
                 description=form.description.data or f"Transfer from {from_account.account_number}"
             )

            db.session.add(sent_txn)
            db.session.add(received_txn)
            db.session.commit()

            flash(f'Successfully transferred ${amount:.2f} from {from_account.account_number} to {to_account.account_number}.', 'success')
            return redirect(url_for('user.dashboard'))

        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred during the transfer: {str(e)}', 'danger')
            # Log the error for debugging
            print(f"Transfer Error: {e}")
            return redirect(url_for('user.transfer_money'))

    return render_template('user/transfer.html', title='Transfer Money', form=form)

@user.route('/transaction-history')
@login_required
def transaction_history():
    if current_user.role != UserRole.USER:
         flash('You do not have permission to view this page.', 'danger')
         return redirect(url_for('admin.dashboard'))

    # Get all transactions related to any of the user's accounts
    account_ids = [acc.id for acc in current_user.accounts.all()]
    transactions = Transaction.query.filter(
        (Transaction.from_account_id.in_(account_ids)) | (Transaction.to_account_id.in_(account_ids))
    ).order_by(Transaction.timestamp.desc()).all()

    return render_template('user/transaction_history.html', title='Transaction History', transactions=transactions)

@user.route('/transaction-history/export/<format>')
@login_required
def export_transaction_history(format):
    if current_user.role != UserRole.USER:
         flash('You do not have permission to perform this action.', 'danger')
         return redirect(url_for('admin.dashboard'))

    account_ids = [acc.id for acc in current_user.accounts.all()]
    transactions = Transaction.query.filter(
        (Transaction.from_account_id.in_(account_ids)) | (Transaction.to_account_id.in_(account_ids))
    ).order_by(Transaction.timestamp.asc()).all() # Order by ascending for history format

    data = []
    for txn in transactions:
        # Determine impact on user's account balance
        if txn.from_account_id in account_ids and txn.to_account_id in account_ids:
            # Internal transfer between user's accounts - list as both debit and credit
            data.append({
                'Date': txn.timestamp.strftime('%Y-%m-%d %H:%M'),
                'Transaction ID': txn.transaction_id,
                'Type': f"{txn.transaction_type.value} (From {Account.query.get(txn.from_account_id).account_number})",
                'Amount': -abs(float(txn.amount)), # Debit
                'Account Number': Account.query.get(txn.from_account_id).account_number,
                'Description': txn.description or 'Internal Transfer',
            })
            data.append({
                'Date': txn.timestamp.strftime('%Y-%m-%d %H:%M'),
                'Transaction ID': txn.transaction_id,
                 'Type': f"{txn.transaction_type.value} (To {Account.query.get(txn.to_account_id).account_number})",
                'Amount': float(txn.amount), # Credit
                'Account Number': Account.query.get(txn.to_account_id).account_number,
                'Description': txn.description or 'Internal Transfer',
            })
        elif txn.from_account_id in account_ids:
             # Outgoing transaction from user's account
             data.append({
                'Date': txn.timestamp.strftime('%Y-%m-%d %H:%M'),
                'Transaction ID': txn.transaction_id,
                'Type': txn.transaction_type.value,
                'Amount': -abs(float(txn.amount)), # Debit
                'Account Number': Account.query.get(txn.from_account_id).account_number,
                'Description': txn.description,
            })
        elif txn.to_account_id in account_ids:
             # Incoming transaction to user's account
             data.append({
                'Date': txn.timestamp.strftime('%Y-%m-%d %H:%M'),
                'Transaction ID': txn.transaction_id,
                'Type': txn.transaction_type.value,
                'Amount': float(txn.amount), # Credit
                'Account Number': Account.query.get(txn.to_account_id).account_number,
                'Description': txn.description,
            })

    if not data:
        flash('No transactions to export.', 'warning')
        return redirect(url_for('user.transaction_history'))

    df = pd.DataFrame(data)
    filename = f'transactions_{current_user.username}_{datetime.now().strftime("%Y%m%d%H%M%S")}'

    if format == 'csv':
        filepath = os.path.join(Config.CSV_FOLDER, f'{filename}.csv')
        df.to_csv(filepath, index=False)
        flash('CSV report generated.', 'success')
        return send_from_directory(Config.CSV_FOLDER, f'{filename}.csv', as_attachment=True)

    elif format == 'pdf':
        filepath = os.path.join(Config.PDF_FOLDER, f'{filename}.pdf')

        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Arial", size=12)

        pdf.cell(200, 10, text="SmartBank Transaction History", ln=True, align='C')
        pdf.cell(200, 10, text=f"Report for: {current_user.full_name} ({current_user.username})", ln=True, align='C')
        pdf.cell(200, 10, text=f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True, align='C')
        pdf.ln(10)

        # Table Header
        pdf.set_font("Arial", size=10, style='B')
        col_widths = [30, 40, 30, 25, 30, 35]
        headers = ['Date', 'Transaction ID', 'Type', 'Amount', 'Account #', 'Description']
        for i, header in enumerate(headers):
            pdf.cell(col_widths[i], 10, header, border=1)
        pdf.ln()

        # Table Rows
        pdf.set_font("Arial", size=9)
        for index, row in df.iterrows():
             pdf.cell(col_widths[0], 10, str(row['Date']), border=1)
             pdf.cell(col_widths[1], 10, str(row['Transaction ID']), border=1)
             pdf.cell(col_widths[2], 10, str(row['Type']), border=1)
             pdf.cell(col_widths[3], 10, f"{row['Amount']:.2f}", border=1, align='R')
             pdf.cell(col_widths[4], 10, str(row['Account Number']), border=1)
             pdf.cell(col_widths[5], 10, str(row['Description']), border=1)
             pdf.ln()


        pdf.output(filepath)
        flash('PDF report generated.', 'success')
        return send_from_directory(Config.PDF_FOLDER, f'{filename}.pdf', as_attachment=True)

    else:
        flash('Invalid export format requested.', 'danger')
        return redirect(url_for('user.transaction_history'))


@user.route('/apply-loan', methods=['GET', 'POST'])
@login_required
def apply_loan():
    if current_user.role != UserRole.USER:
         flash('You do not have permission to perform this action.', 'danger')
         return redirect(url_for('admin.dashboard'))

    form = LoanApplicationForm()
    # Populate disbursement account choices with user's non-loan accounts
    # Assuming Home Loan, Farmer Loan, Gold Loan are loan accounts, exclude them from disbursement options
    non_loan_account_types = [AccountType.SAVINGS, AccountType.CURRENT, AccountType.FOREX]
    form.disbursement_account.choices = [(acc.id, f"{acc.account_number} ({acc.account_type.value})")
                                        for acc in current_user.accounts.all() if acc.account_type in non_loan_account_types]

    if not form.disbursement_account.choices:
         flash('You need a Savings, Current, or Forex account to receive loan funds.', 'warning')
         # Clear form choices so validation fails naturally or render template without choices
         form.disbursement_account.choices = [] # Prevent validation error if required=True but no choices

    if form.validate_on_submit():
        # Find the selected disbursement account
        disbursement_account = Account.query.get(form.disbursement_account.data)

        if not disbursement_account or disbursement_account.user_id != current_user.id:
             flash('Invalid disbursement account selected.', 'danger')
             return redirect(url_for('user.apply_loan'))

        loan = Loan(
            user_id=current_user.id,
            loan_type=form.loan_type.data,
            amount_requested=form.amount_requested.data,
            term_months=form.term_months.data,
            status=LoanStatus.PENDING,
            disbursement_account_id=disbursement_account.id # Link the account
        )
        db.session.add(loan)
        db.session.commit()
        flash('Loan application submitted successfully. Status is Pending.', 'success')
        return redirect(url_for('user.dashboard'))
    return render_template('user/apply_loan.html', title='Apply for Loan', form=form)

@user.route('/loan/<int:loan_id>')
@login_required
def loan_details(loan_id):
    if current_user.role != UserRole.USER:
         flash('You do not have permission to view this page.', 'danger')
         return redirect(url_for('admin.dashboard'))

    loan = Loan.query.get_or_404(loan_id)
    if loan.user_id != current_user.id:
        flash('You do not have access to this loan.', 'danger')
        return redirect(url_for('user.dashboard'))
    return render_template('user/loan_details.html', title='Loan Details', loan=loan)

@user.route('/kyc/upload', methods=['GET', 'POST'])
@login_required
def kyc_upload():
    if current_user.role != UserRole.USER:
         flash('You do not have permission to perform this action.', 'danger')
         return redirect(url_for('admin.dashboard'))

    if current_user.kyc_verified:
        flash('Your KYC is already verified.', 'info')
        return redirect(url_for('user.dashboard'))

    form = KYCUploadForm()
    if form.validate_on_submit():
        f = form.kyc_file.data
        if f and allowed_file(f.filename):
            filename = secure_filename(f.filename)
            # Add user ID and timestamp to filename to ensure uniqueness
            filename_base, file_extension = os.path.splitext(filename)
            unique_filename = f"{current_user.id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename_base}{file_extension}"
            filepath = os.path.join(Config.UPLOAD_FOLDER, unique_filename)

            try:
                f.save(filepath)
                current_user.kyc_filename = unique_filename # Store just the filename
                db.session.commit()
                flash('KYC document uploaded successfully. Waiting for verification.', 'success')
                return redirect(url_for('user.dashboard'))
            except Exception as e:
                 db.session.rollback()
                 flash(f'An error occurred during file upload: {str(e)}', 'danger')
                 print(f"File Upload Error: {e}")
        else:
            flash('Invalid file type or no file selected.', 'danger')
    return render_template('user/kyc_upload.html', title='Upload KYC', form=form)

# Optional: View uploaded KYC (requires admin permission in production)
# @user.route('/kyc/view/<filename>')
# @login_required
# def view_kyc(filename):
#     # In a real app, check if user is admin OR if the file belongs to the current user AND KYC is pending/rejected
#     # For this simulation, a simple admin check might be needed, or just link to the static file
#     if not current_user.is_admin: # Placeholder check
#          flash('Access denied.', 'danger')
#          return redirect(url_for('user.dashboard'))
#     # Basic check: Ensure filename belongs to the user (for users viewing their own pending doc)
#     # if not filename.startswith(f"{current_user.id}_"):
#     #     flash('Access denied.', 'danger')
#     #     return redirect(url_for('user.dashboard'))
#
#     try:
#          return send_from_directory(Config.UPLOAD_FOLDER, filename)
#     except FileNotFoundError:
#          flash('File not found.', 'danger')
#          return redirect(url_for('user.dashboard'))

```
```python
