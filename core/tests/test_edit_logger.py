"""Tests for core.services.edit_logger — audit trail logging."""

from datetime import date

from django.test import TestCase

from core.models import EditLog
from core.services.edit_logger import log_edits


class LogEditsTests(TestCase):
    def test_bulk_creates_changed_fields_only(self):
        changes = [
            ("name", "old", "new"),
            ("balance", "100", "100"),  # same — should be skipped
            ("date", "2024-01-01", "2024-02-01"),
        ]
        log_edits("Factories", 1, changes)
        self.assertEqual(EditLog.objects.count(), 2)
        fields_logged = set(EditLog.objects.values_list("field_name", flat=True))
        self.assertEqual(fields_logged, {"name", "date"})

    def test_empty_changes(self):
        log_edits("Factories", 1, [])
        self.assertEqual(EditLog.objects.count(), 0)

    def test_all_unchanged(self):
        changes = [("a", "x", "x"), ("b", "y", "y")]
        log_edits("Test", 1, changes)
        self.assertEqual(EditLog.objects.count(), 0)

    def test_str_comparison(self):
        """str(0) != str(0.00) so this logs the change."""
        log_edits("Test", 1, [("val", 0, 0.00)])
        # str(0) = "0", str(0.00) = "0.0" — different
        self.assertEqual(EditLog.objects.count(), 1)
