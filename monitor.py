"""Timer-only keepalive loop with backoff for failures."""

import logging
import time

from config import MAX_BACKOFF, REFRESH_INTERVAL


def run(refresh_interval=REFRESH_INTERVAL, max_backoff=MAX_BACKOFF, refresh=None, sleep=time.sleep):
    if refresh is None:
        raise ValueError("a portal session refresh function is required")
    failures = 0
    while True:
        try:
            refreshed = refresh()
            if refreshed:
                failures = 0
                delay = refresh_interval
                logging.info("portal keepalive verified; next refresh in %s seconds", delay)
            else:
                failures += 1
                delay = min(refresh_interval * (2 ** (failures - 1)), max_backoff)
                logging.warning("portal keepalive not verified; retry in %s seconds", delay)
            sleep(delay)
        except KeyboardInterrupt:
            raise
        except Exception as error:
            failures += 1
            delay = min(refresh_interval * (2 ** (failures - 1)), max_backoff)
            logging.error("portal refresh failed (%s); retry in %s seconds", type(error).__name__, delay)
            sleep(delay)
