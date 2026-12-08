#app/routes.py

from flask import Blueprint, jsonify, request,render_template   
from datetime import datetime
from decimal import Decimal, InvalidOperation
from app.database import get_db_session
from app.models import Expense
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func



main_bp  = Blueprint("main", __name__)

MAX_EXPENSE_AMOUNT = Decimal("99999999.99")

from flask import Blueprint, jsonify, request,render_template 
@main_bp.route("/", methods=["GET"])
def index():
    """Serve the single-page frontend."""
    return render_template("index.html")

@main_bp.route("/health", methods=["GET"])
def health_check():
    """Verify that the Flask application is running."""
    return jsonify({
        "status": "ok",
        "message": "Application is running"
    }), 200


@main_bp.route("/api/expenses", methods = ["POST"])
def create_expense():
    """Create a new expense record in PostgreSQL."""
    # 1. Ensure request body is valid JSON
    if not request.is_json:
        return jsonify({"error":"Content-Type must be application/json."}),400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid or malformed JSON payload."}), 400

    # 2. Validate 'description' (Required, non-empty string, max 150 chars)

    description = data.get("description")

    if not isinstance(description,str) or not description.strip():
        return jsonify({"error": "Description is required and must be a non-empty string."}), 400
    description  = description.strip()

    if len(description) > 150:
        return jsonify({"error": "Description must not exceed 150 characters."}), 400

    # 3. Validate 'amount' (Required, numeric, > 0, <= 99999999.99, max 2 decimal places)

    raw_amount = data.get("amount")

    if raw_amount is None or isinstance(raw_amount, bool):

        return jsonify({"error": "Amount is required and must be a valid number."}),400

    try:
        amount = Decimal(str(raw_amount))
    except InvalidOperation:
        return jsonify({"error": "Amount must be a valid numeric value."}), 400

    if not amount.is_finite() or amount <= 0:

        return jsonify({"error": "Amount must be greater than zero."}), 400

    # Reject amounts with more than 2 significant decimal places (e.g., 200.567)
    normalized_amount = amount.normalize()
    if normalized_amount.as_tuple().exponent < -2:
        return jsonify({"error": "Amount must not have more than 2 decimal places."}), 400

    # Reject amounts exceeding PostgreSQL NUMERIC(10, 2) max limit
    if amount > MAX_EXPENSE_AMOUNT:
        return jsonify({"error": "Amount must not exceed 99,999,999.99."}), 400

    # Quantize to 2 decimal places to match Numeric(10, 2)
    amount = amount.quantize(Decimal("0.01"))

    # 4. Validate 'category' (Required, non-empty string, max 50 chars)

    category = data.get("category")

    if not isinstance(category, str) or not category.strip():
        return jsonify({"error": "Category is required and must be a non-empty string."}), 400
    category = category.strip()
    if len(category) > 50:
        return jsonify({"error": "Category must not exceed 50 characters."}), 400

    raw_date = data.get("expense_date")
    if not isinstance(raw_date, str) or len(raw_date.strip()) != 10:
        return jsonify({"error": "Expense date is required in YYYY-MM-DD format."}), 400

    try:
        expense_date = datetime.strptime(raw_date.strip(), "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid expense_date. Use a valid calendar date in YYYY-MM-DD format."}), 400

    # 6. Validate 'notes' (Optional, string, max 500 chars)

    notes = data.get("notes")
    if notes is not None:
        if not isinstance(notes, str):
            return jsonify({"error": "Notes must be a string."}), 400
        notes = notes.strip()
        if len(notes) > 500:
            return jsonify({"error": "Notes must not exceed 500 characters."}), 400
        if notes == "":
            notes = None

    # 7. Save to PostgreSQL using SQLAlchemy Session


    # 7. Save to PostgreSQL using the context manager

    try:
        with get_db_session() as session:

            new_expense = Expense(
                description=description,
                amount=amount,
                category=category,
                expense_date=expense_date,
                notes=notes,
            )

            session.add(new_expense)
            session.commit()
            session.refresh(new_expense)

            response_data = {
                "id": new_expense.id,
                "description": new_expense.description,
                "amount": f"{new_expense.amount:.2f}",
                "category": new_expense.category,
                "expense_date": new_expense.expense_date.isoformat(),
                "notes": new_expense.notes,
            }

        return jsonify(response_data), 201

    except SQLAlchemyError:
        return jsonify({
            "error": "Failed to save expense due to a database error."
        }), 500


@main_bp.route("/api/expenses", methods=["GET"])
def get_all_expenses():
    """Retrieve all expense records from the database."""

    try:
        with get_db_session() as session:

            # 1. Retrieve all expenses, newest first
            expenses = (
                session.query(Expense)
                .order_by(Expense.expense_date.desc())
                .all()
            )

            # 2. Convert database objects into dictionaries
            expenses_list = []

            for expense in expenses:
                expenses_list.append({
                    "id": expense.id,
                    "description": expense.description,
                    "amount": f"{expense.amount:.2f}",
                    "category": expense.category,
                    "expense_date": expense.expense_date.isoformat(),
                    "notes": expense.notes,
                })

            # 3. Calculate total records
            total = len(expenses_list)

        # 4. Return JSON response
        return jsonify({
            "expenses": expenses_list,
            "total": total
        }), 200

    except SQLAlchemyError:
        return jsonify({
            "error": "Failed to retrieve expenses due to a database error."
        }), 500



@main_bp.route("/api/expenses/<int:expense_id>", methods=["GET"])
def get_expense_by_id(expense_id):
    """Get a particular expense by its ID."""
    try:
        
        with get_db_session() as session:
            expense = (
                session.query(Expense)
                .filter(Expense.id == expense_id)
                .first()
            )
            if expense is None:
                return jsonify({"error": "Expense not found."}), 404
            
            expense_data = {
                "id": expense.id,
                "description": expense.description,
                "amount": f"{expense.amount:.2f}",
                "category": expense.category,
                "expense_date": expense.expense_date.isoformat(),
                "notes": expense.notes
            }

        return jsonify(expense_data), 200

    except SQLAlchemyError:
        return jsonify({
            "error":"Failed to retrieve expense due to a database error."
        }), 500


@main_bp.route("/api/expenses/<int:expense_id>",methods=["PUT"])
def update_expense_by_id(expense_id):

    """Update a particular expense by its ID."""

    # 1. Ensure request body is valid JSON
    if not request.is_json:
        return jsonify({"error":"Content-Type must be application/json."}),400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid or malformed JSON payload."}), 400

    # 2. Validate 'description' (Required, non-empty string, max 150 chars)

    description = data.get("description")

    if not isinstance(description,str) or not description.strip():
        return jsonify({"error": "Description is required and must be a non-empty string."}), 400
    description  = description.strip()

    if len(description) > 150:
        return jsonify({"error": "Description must not exceed 150 characters."}), 400

    # 3. Validate 'amount' (Required, numeric, > 0, <= 99999999.99, max 2 decimal places)

    raw_amount = data.get("amount")

    if raw_amount is None or isinstance(raw_amount, bool):

        return jsonify({"error": "Amount is required and must be a valid number."}),400

    try:
        amount = Decimal(str(raw_amount))
    except InvalidOperation:
        return jsonify({"error": "Amount must be a valid numeric value."}), 400

    if not amount.is_finite() or amount <= 0:

        return jsonify({"error": "Amount must be greater than zero."}), 400

    # Reject amounts with more than 2 significant decimal places (e.g., 200.567)
    normalized_amount = amount.normalize()
    if normalized_amount.as_tuple().exponent < -2:
        return jsonify({"error": "Amount must not have more than 2 decimal places."}), 400

    # Reject amounts exceeding PostgreSQL NUMERIC(10, 2) max limit
    if amount > MAX_EXPENSE_AMOUNT:
        return jsonify({"error": "Amount must not exceed 99,999,999.99."}), 400

    # Quantize to 2 decimal places to match Numeric(10, 2)
    amount = amount.quantize(Decimal("0.01"))

    # 4. Validate 'category' (Required, non-empty string, max 50 chars)

    category = data.get("category")

    if not isinstance(category, str) or not category.strip():
        return jsonify({"error": "Category is required and must be a non-empty string."}), 400
    category = category.strip()
    if len(category) > 50:
        return jsonify({"error": "Category must not exceed 50 characters."}), 400

    raw_date = data.get("expense_date")
    if not isinstance(raw_date, str) or len(raw_date.strip()) != 10:
        return jsonify({"error": "Expense date is required in YYYY-MM-DD format."}), 400

    try:
        expense_date = datetime.strptime(raw_date.strip(), "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid expense_date. Use a valid calendar date in YYYY-MM-DD format."}), 400

    # 6. Validate 'notes' (Optional, string, max 500 chars)

    notes = data.get("notes")
    if notes is not None:
        if not isinstance(notes, str):
            return jsonify({"error": "Notes must be a string."}), 400
        notes = notes.strip()
        if len(notes) > 500:
            return jsonify({"error": "Notes must not exceed 500 characters."}), 400
        if notes == "":
            notes = None

    # 3. Database operations

    try:
        
        with get_db_session() as session:
            expense = (
                session.query(Expense)
                .filter(Expense.id == expense_id)
                .first()
            )
            if expense is None:
                return jsonify({"error": "Expense not found."}), 404

            # Update the existing Expense object

            expense.description = description
            expense.amount = amount
            expense.category = category
            expense.expense_date = expense_date
            expense.notes = notes
            # Commit the transaction and refresh

            session.commit()
            session.refresh(expense)
            # Return the updated expense as JSON (200 OK)

            updated_expense = {
                "id": expense.id,
                "description": expense.description,
                "amount": f"{expense.amount:.2f}",
                "category": expense.category,
                "expense_date": expense.expense_date.isoformat(),
                "notes": expense.notes,
            }

        return jsonify(updated_expense),200

    except SQLAlchemyError:

        return jsonify({
            "error": "Failed to update expense due to a database error."
        }), 500


@main_bp.route("/api/expenses/<int:expense_id>",methods=["DELETE"])
def delete_expense_by_id(expense_id):

    """Delete a particular expense by its ID."""
    try:

        with get_db_session() as session:

            expense = (session.query(Expense).filter(Expense.id == expense_id).first())

            if expense is None:
                return jsonify({"error": "Expense not found."}), 404

            deleted_id = expense.id

            session.delete(expense)

            session.commit()


        return jsonify({
            "message": "Expense deleted successfully.",
            "id": deleted_id
        }),200

    except SQLAlchemyError:
        return jsonify({
            "error": "Failed to delete expense due to a database error."
        }), 500
    


@main_bp.route("/api/expenses/summary", methods=["GET"])
def get_expense_summary():
    """Calculate expense statistics for the dashboard."""

    try:
        with get_db_session() as session:

            # 1. Calculate total expenses and total amount
            total_expenses, total_amount = (
                session.query(
                    func.count(Expense.id),
                    func.coalesce(func.sum(Expense.amount), 0)
                ).one()
            )

            # 2. Calculate category-wise spending
            category_results = (
                session.query(
                    Expense.category,
                    func.sum(Expense.amount).label("total")
                )
                .group_by(Expense.category)
                .order_by(func.sum(Expense.amount).desc(),Expense.category.asc())
                .all()
            )

            category_summary = []

            for category, total in category_results:
                category_summary.append({
                    "category": category,
                    "total": f"{total:.2f}"
                })

            # 3. Retrieve five most recent expenses
            recent_records = (
                session.query(Expense)
                .order_by(
                    Expense.expense_date.desc(),
                    Expense.id.desc()
                )
                .limit(5)
                .all()
            )

            recent_expenses = []

            for expense in recent_records:
                recent_expenses.append({
                    "id": expense.id,
                    "description": expense.description,
                    "amount": f"{expense.amount:.2f}",
                    "category": expense.category,
                    "expense_date": expense.expense_date.isoformat(),
                    "notes": expense.notes
                })

            # 4. Prepare the final response
            summary = {
                "total_expenses": total_expenses,
                "total_amount": f"{total_amount:.2f}",
                "category_summary": category_summary,
                "recent_expenses": recent_expenses
            }

        # 5. Return JSON response
        return jsonify(summary), 200

    except SQLAlchemyError:
        return jsonify({
            "error": "Failed to retrieve expense summary due to a database error."
        }), 500
