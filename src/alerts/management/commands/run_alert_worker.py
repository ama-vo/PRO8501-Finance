import asyncio
import logging

from django.core.management.base import BaseCommand

from alerts.worker import Watcher

# To listen the live prices that we got on Yahoo finance and triggers alerts


class Command(BaseCommand):
    def handle(self, *args, **options):
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S"
        )
        self.stdout.write("Alert worker started (press Ctrl+C to stop)")
        try:
            asyncio.run(Watcher().run())
        except KeyboardInterrupt:
            self.stdout.write("Alert worker stopped")
