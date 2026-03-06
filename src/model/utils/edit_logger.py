"""
Utility for recording field-level changes to the Edit_Log audit table.

Call inside an open transaction before committing edits.
"""

from datetime import datetime


def log_edit(cursor, table_name, record_id, field_name, old_value, new_value):
    """Records a single field change to the Edit_Log table.

    Args:
        cursor: An active ``sqlite3.Cursor`` inside a transaction.
        table_name: Name of the table being edited (e.g. 'Factory_Purchases_Bills').
        record_id: Primary key of the edited record.
        field_name: Column name that was changed (e.g. 'total_amount').
        old_value: The previous value (will be stored as TEXT).
        new_value: The new value (will be stored as TEXT).
    """
    cursor.execute(
        "INSERT INTO Edit_Log (table_name, record_id, field_name, old_value, new_value, edit_date) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            table_name,
            record_id,
            field_name,
            str(old_value),
            str(new_value),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )


def log_edits(cursor, table_name, record_id, changes):
    """Records multiple field changes at once.

    Args:
        cursor: An active ``sqlite3.Cursor`` inside a transaction.
        table_name: Name of the table being edited.
        record_id: Primary key of the edited record.
        changes: A list of ``(field_name, old_value, new_value)`` tuples.
                 Only fields where ``old_value != new_value`` are logged.
    """
    edit_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for field_name, old_value, new_value in changes:
        if str(old_value) != str(new_value):
            cursor.execute(
                "INSERT INTO Edit_Log (table_name, record_id, field_name, old_value, new_value, edit_date) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    table_name,
                    record_id,
                    field_name,
                    str(old_value),
                    str(new_value),
                    edit_date,
                ),
            )
