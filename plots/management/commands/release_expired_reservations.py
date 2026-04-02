from django.core.management.base import BaseCommand
from django.utils import timezone
from plots.models import Plot

class Command(BaseCommand):
    help = 'Release reserved plots after 24 hours'

    def handle(self, *args, **kwargs):
        expired = Plot.objects.filter(
            status='reserved',
            hold_expiry__lt=timezone.now()
        )
        count = expired.count()
        expired.update(status='available', hold_expiry=None)
        self.stdout.write(self.style.SUCCESS(f'Released {count} expired reserved plots'))