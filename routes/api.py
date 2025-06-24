# smartbank/routes/api.py

from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, JWTManager
from werkzeug.security import check_password_hash
from smartbank.models import User, Account, Transaction, TransactionType
from smartbank.app import db, jwt # Use the initialized JWTManager
import uuid
from decimal import Decimal
from sqlalchemy.exc import SQLAlchemyError

api = Blueprint('api', __name__)

# Custom decorator for API key authentication (alternative or alongside JWT)
# def api_key_required(func):
#     def decorated_view(*args, **kwargs):
#         api_key = request.headers.get('X-API-Key')
#         # Simple static API key check (replace with dynamic/DB lookup in prod)
#         if api_key != 'YOUR_STATIC_API_KEY': # Replace with a real key
#             return jsonify({"msg": "Invalid API Key"}), 401
#         return func(*args, **kwargs)
#     decorated_view.__name__ = func.__name__
#     return decorated_view

@api.route('/token', methods=['POST'])
def create_token():
    """
    Endpoint to generate JWT token for API access.
    Requires username/email and password in the request body.
    """
    username_or_email = request.json.get("username_or_email", None)
    password = request.json.get("password", None)

    user = User.query.filter(
        (User.username == username_or_email) | (User.email == username_or_email)
    ).first()

    if user is None or not check_password_hash(user.password_hash, password):
        return jsonify({"msg": "Bad username/email or password"}), 401

    # Identity can be anything that is serializable to JSON
    access_token = create_access_token(identity=user.id)
    return jsonify(access_token=access_token)


@api.route('/user/details', methods=['GET'])
@jwt_required()
def get_user_details():
    """
    Get details of the currently authenticated user via JWT.
    """
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)

    if user is None:
         return jsonify({"msg": "User not found"}), 404

    user_data = {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "address": user.address,
        "date_joined": user.date_joined.isoformat(),
        "kyc_verified": user.kyc_verified
        # Do not expose sensitive info like password hash, kyc_filename etc.
    }
    return jsonify(user_data)

@api.route('/accounts', methods=['GET'])
@jwt_required()
def get_user_accounts():
    """
    Get all accounts for the currently authenticated user via JWT.
    """
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)

    if user is None:
         return jsonify({"msg": "User not found"}), 404

    accounts_data = []
    for account in user.accounts.all():
        accounts_data.append({
            "id": account.id,
            "account_number": account.account_number,
            "account_type": account.account_type.value,
            "balance": str(account.balance), # Convert Decimal to string
            "date_created": account.date_created.isoformat(),
            "is_active": account.is_active,
            "branch": account.branch
        })
    return jsonify(accounts_data)

@api.route('/account/<string:account_number>/balance', methods=['GET'])
@jwt_required()
def get_account_balance(account_number):
    """
    Get balance for a specific account number belonging to the user.
    """
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)

    if user is None:
         return jsonify({"msg": "User not found"}), 404

    account = Account.query.filter_by(account_number=account_number, user_id=user.id).first()

    if not account:
        return jsonify({"msg": "Account not found or does not belong to the user"}), 404

    return jsonify({
        "account_number": account.account_number,
        "account_type": account.account_type.value,
        "balance": str(account.balance) # Convert Decimal to string
    })


@api.route('/account/<string:account_number>/transactions', methods=['GET'])
@jwt_required()
def get_account_transactions(account_number):
    """
    Get transactions for a specific account number belonging to the user.
    """
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)

    if user is None:
         return jsonify({"msg": "User not found"}), 404

    account = Account.query.filter_by(account_number=account_number, user_id=user.id).first()

    if not account:
        return jsonify({"msg": "Account not found or does not belong to the user"}), 404

    # Get transactions related to this specific account
    transactions = Transaction.query.filter(
        (Transaction.from_account_id == account.id) | (Transaction.to_account_id == account.id)
    ).order_by(Transaction.timestamp.desc()).limit(50).all() # Limit for API

    transactions_data = []
    for txn in transactions:
        transactions_data.append({
            "transaction_id": txn.transaction_id,
            "timestamp": txn.timestamp.isoformat(),
            "type": txn.transaction_type.value,
            "amount": str(txn.amount),
            "from_account": Account.query.get(txn.from_account_id).account_number if txn.from_account_id else None,
            "to_account": Account.query.get(txn.to_account_id).account_number if txn.to_account_id else None,
            "description": txn.description,
            "impact": "debit" if txn.from_account_id == account.id else "credit" # Indicate impact from account's perspective
        })

    return jsonify(transactions_data)

@api.route('/transfer', methods=['POST'])
@jwt_required()
def api_transfer():
    """
    Perform a money transfer via API.
    Requires from_account_number, to_account_number, amount in the request body.
    """
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)

    if user is None:
         return jsonify({"msg": "User not found"}), 404

    data = request.get_json()
    from_account_number = data.get('from_account_number')
    to_account_number = data.get('to_account_number')
    amount_str = data.get('amount')
    description = data.get('description')

    if not all([from_account_number, to_account_number, amount_str]):
        return jsonify({"msg": "Missing required parameters (from_account_number, to_account_number, amount)"}), 400

    try:
        amount = Decimal(amount_str)
        if amount <= 0:
             return jsonify({"msg": "Amount must be positive"}), 400
    except ValueError:
        return jsonify({"msg": "Invalid amount format"}), 400

    from_account = Account.query.filter_by(account_number=from_account_number, user_id=user.id).first()
    to_account = Account.query.filter_by(account_number=to_account_number).first()

    if not from_account:
        return jsonify({"msg": "Source account not found or does not belong to you"}), 404

    if not to_account:
        return jsonify({"msg": "Destination account not found"}), 404

    if from_account.id == to_account.id:
        return jsonify({"msg": "Cannot transfer to the same account"}), 400

    if from_account.balance < amount:
        return jsonify({"msg": "Insufficient balance"}), 400

    try:
        # Perform the transfer
        from_account.balance -= amount
        to_account.balance += amount

        # Record transactions
        transaction_id = str(uuid.uuid4())

        sent_txn = Transaction(
            transaction_id=transaction_id,
            from_account_id=from_account.id,
            to_account_id=to_account.id,
            amount=amount,
            transaction_type=TransactionType.TRANSFER_SENT,
            description=description or f"API Transfer to {to_account.account_number}"
        )
        received_txn = Transaction(
             transaction_id=transaction_id,
             from_account_id=from_account.id,
             to_account_id=to_account.id,
             amount=amount,
             transaction_type=TransactionType.TRANSFER_RECEIVED,
             description=description or f"API Transfer from {from_account.account_number}"
         )

        db.session.add(sent_txn)
        db.session.add(received_txn)
        db.session.commit()

        return jsonify({
            "msg": "Transfer successful",
            "transaction_id": transaction_id,
            "from_account": from_account.account_number,
            "to_account": to_account.account_number,
            "amount": str(amount),
            "new_balance": str(from_account.balance) # Sender's new balance
        }), 200

    except SQLAlchemyError as e:
        db.session.rollback()
        return jsonify({"msg": "Database error during transfer", "error": str(e)}), 500
    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "An unexpected error occurred", "error": str(e)}), 500


# Add more API endpoints as needed (e.g., apply for loan via API, check loan status)
# Example: Apply for Loan via API (simplified)
# @api.route('/loan/apply', methods=['POST'])
# @jwt_required()
# def api_apply_loan():
#     current_user_id = get_jwt_identity()
#     user = User.query.get(current_user_id)
#
#     if user is None:
#          return jsonify({"msg": "User not found"}), 404
#
#     data = request.get_json()
#     loan_type = data.get('loan_type') # e.g., 'Home Loan', 'Farmer Loan', 'Gold Loan'
#     amount_requested_str = data.get('amount_requested')
#     term_months = data.get('term_months')
#     disbursement_account_number = data.get('disbursement_account_number')
#
#     if not all([loan_type, amount_requested_str, term_months, disbursement_account_number]):
#          return jsonify({"msg": "Missing required parameters"}), 400
#
#     try:
#         amount_requested = Decimal(amount_requested_str)
#         term_months = int(term_months)
#         if amount_requested <= 0 or term_months <= 0:
#             return jsonify({"msg": "Amount and term must be positive"}), 400
#     except (ValueError, TypeError):
#         return jsonify({"msg": "Invalid amount or term format"}), 400
#
#     disbursement_account = Account.query.filter_by(account_number=disbursement_account_number, user_id=user.id).first()
#
#     if not disbursement_account:
#         return jsonify({"msg": "Disbursement account not found or does not belong to you"}), 404
#
#     # Basic validation for loan type string (should match expected types)
#     valid_loan_types = ['Home Loan', 'Farmer Loan', 'Gold Loan'] # Keep in sync with models/forms
#     if loan_type not in valid_loan_types:
#          return jsonify({"msg": f"Invalid loan type. Must be one of: {', '.join(valid_loan_types)}"}), 400
#
#     try:
#         loan = Loan(
#             user_id=user.id,
#             loan_type=loan_type,
#             amount_requested=amount_requested,
#             term_months=term_months,
#             status=LoanStatus.PENDING,
#             disbursement_account_id=disbursement_account.id
#         )
#         db.session.add(loan)
#         db.session.commit()
#         return jsonify({
#             "msg": "Loan application submitted successfully",
#             "loan_id": loan.id,
#             "status": loan.status.value
#         }), 201 # Created
#
#     except SQLAlchemyError as e:
#         db.session.rollback()
#         return jsonify({"msg": "Database error during application", "error": str(e)}), 500
#     except Exception as e:
#         db.session.rollback()
#         return jsonify({"msg": "An unexpected error occurred", "error": str(e)}), 500
```
```python
