"""
Records field-level changes to the EditLog audit table.

Call inside an open ``transaction.atomic()`` before committing edits.
"""

from datetime import date

from core.models import EditLog


def log_edits(table_name, record_id, changes):
    """Records multiple field changes at once.

    Args:
        table_name: Name of the table being edited.
        record_id: Primary key of the edited record.
        changes: A list of ``(field_name, old_value, new_value)`` tuples.
                 Only fields where ``old_value != new_value`` are logged.
    """
    today = date.today()
    records = [
        EditLog(
            table_name=table_name,
            record_id=record_id,
            field_name=field_name,
            old_value=str(old_value),
            new_value=str(new_value),
            edit_date=today,
        )
        for field_name, old_value, new_value in changes
        if str(old_value) != str(new_value)
    ]
    if records:
        EditLog.objects.bulk_create(records)
