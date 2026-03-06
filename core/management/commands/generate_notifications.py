"""Management command to generate all notifications."""

from django.core.management.base import BaseCommand

from core.services.notification_service import generate_all_notifications


class Command(BaseCommand):
    help = "Generate stale-factory, late-payment, and low-stock notifications."

    def handle(self, *args, **options):
        generate_all_notifications()
        self.stdout.write(self.style.SUCCESS("Notifications generated successfully."))
