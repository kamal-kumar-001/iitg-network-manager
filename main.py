#!/usr/bin/env python3
"""IITG captive portal monitor with dynamic keepalive and login recovery."""

import argparse
import logging

from connectivity import probe
from config import REFRESH_INTERVAL
from monitor import run
from auth import authenticate_from_systemd, portal_session_from_systemd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="run one bounded connectivity check")
    sub.add_parser("authenticate", help="submit one permitted portal login attempt using systemd credentials")
    monitor = sub.add_parser("monitor", help="send scheduled portal keepalives until stopped")
    monitor.add_argument("--refresh-interval", type=int, default=REFRESH_INTERVAL,
                         help="seconds between keepalive GET requests (default: 1500)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.command == "status":
        state, detail = probe()
        print(f"{state}: {detail}")
        return 0 if state == "connected" else 1
    if args.command == "authenticate":
        try:
            if authenticate_from_systemd():
                print("Authentication and independent internet check succeeded")
                return 0
            print("Authentication was not confirmed by external HTTPS checks")
            return 1
        except Exception as error:
            logging.error("Authentication attempt failed (%s)", type(error).__name__)
            return 1
    try:
        session = portal_session_from_systemd()
        run(refresh_interval=max(30, args.refresh_interval), refresh=session.refresh)
    except KeyboardInterrupt:
        logging.info("monitor stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
