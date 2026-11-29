import signal
import time

from django.core.management.base import BaseCommand

from everybranch.genealogy.services import refresh_tiers
from everybranch.printing.worker import run_once


class Command(BaseCommand):
    help = "Process print/export jobs and daily maintenance. Run one or more of these."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process waiting jobs and exit")
        parser.add_argument("--poll", type=float, default=2.0, help="Seconds between checks")

    def handle(self, *args, once: bool, poll: float, **options):
        stop = {"now": False}
        signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))
        last_daily = 0.0
        self.stdout.write("EveryBranch worker started.")
        while not stop["now"]:
            if time.time() - last_daily > 24 * 3600:
                # People cross the 18- and 100-year privacy boundaries over time (ADR-0002).
                changed = refresh_tiers()
                self.stdout.write(f"Privacy tiers refreshed ({changed} changed).")
                last_daily = time.time()
            worked = run_once()
            if once and not worked:
                break
            if not worked:
                time.sleep(poll)
