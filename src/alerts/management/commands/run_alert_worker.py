import asyncio
import logging

from django.core.management.base import BaseCommand

from alerts.worker import Watcher


class Command(BaseCommand):
    help = 'Listens to live prices (Yahoo Finance) and triggers alerts. Leave it running.'

    def handle(self, *args, **options):
        logging.basicConfig(level=logging.INFO, format='%(asctime)s  %(message)s', datefmt='%H:%M:%S')
        self.stdout.write('Alert worker started (press Ctrl+C to stop)')
        try:
            asyncio.run(Watcher().run())
        except KeyboardInterrupt:
            self.stdout.write('Alert worker stopped')
