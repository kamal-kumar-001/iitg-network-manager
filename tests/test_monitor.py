import unittest
from unittest.mock import patch

from monitor import run


class MonitorTests(unittest.TestCase):
    def test_refreshes_only_on_timer(self):
        now, calls, delays = [0], [], []
        def refresh():
            calls.append(now[0])
            return True
        def sleep(delay):
            delays.append(delay)
            now[0] += delay
            if len(delays) == 2:
                raise KeyboardInterrupt
        with patch("monitor.logging.info"):
            with self.assertRaises(KeyboardInterrupt):
                run(refresh_interval=1500, refresh=refresh, sleep=sleep)
        self.assertEqual(calls, [0, 1500])
        self.assertEqual(delays, [1500, 1500])

    def test_failed_refresh_uses_bounded_backoff(self):
        now, calls, delays = [0], [], []
        def refresh():
            calls.append(now[0])
            return False
        def sleep(delay):
            delays.append(delay)
            now[0] += delay
            if len(delays) == 3:
                raise KeyboardInterrupt
        with patch("monitor.logging.warning"):
            with self.assertRaises(KeyboardInterrupt):
                run(refresh_interval=10, max_backoff=15, refresh=refresh, sleep=sleep)
        self.assertEqual(calls, [0, 10, 25])
        self.assertEqual(delays, [10, 15, 15])

    def test_refresh_exception_does_not_log_exception_message(self):
        def fail(): raise RuntimeError("SENSITIVE_URL_TOKEN")
        with patch("monitor.logging.error") as logger:
            with self.assertRaises(KeyboardInterrupt):
                run(refresh_interval=10, max_backoff=10, refresh=fail,
                    sleep=lambda _delay: (_ for _ in ()).throw(KeyboardInterrupt()))
        self.assertEqual(logger.call_args.args[0], "portal refresh failed (%s); retry in %s seconds")
        self.assertNotIn("SENSITIVE_URL_TOKEN", repr(logger.call_args))


if __name__ == "__main__":
    unittest.main()
