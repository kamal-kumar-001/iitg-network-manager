# IITG Network Monitor

A portable, headless keepalive service for Ubuntu. It uses only Python's standard library. On startup it logs in, captures the portal's dynamic keepalive URL and cookie jar in memory, then sends one keepalive GET every 1,500 seconds. There is no 120-second connectivity polling. Each refresh is verified with an independent HTTPS check. Portal credentials live in the ignored `.env` file and are delivered to the service using a systemd credential, not process environment variables.

## Current findings

- Live verification on 2026-11-27 used an Ubuntu 24.04 host with Ethernet up and a default route configured.
- DNS resolution for `agnigarh.iitg.ac.in` was intermittent during diagnosis. `curl` and Python `urllib` each retrieved the 3,798-byte login page with TLS verification enabled when DNS worked; `urllib` negotiated TLS 1.3. `requests` failures alternated between DNS failure and `RemoteDisconnected`, so the evidence does not establish a consistent HTTP-library incompatibility.
- The portal warns to use Firefox only. After clearing the existing session, a headless form-login succeeded, the code captured and validated the dynamic `/keepalive?...` URL without logging it, and an independent HTTPS check returned HTTP 204. The first periodic GET is scheduled 1,500 seconds after startup and remains to be observed.

## Requirements and portability

- Ubuntu/Linux with systemd credential support (`LoadCredential=`); verified on systemd 255.
- Python 3 and the `ip` and `ping` system utilities.
- No pip dependencies; `requirements.txt` is intentionally empty.
- Configure portal credentials locally on each machine. Never commit `.env` or credential files.

Clone or copy this directory to `/opt/iitg-network-manager`, create `.env` from `.env.example`, enter portal credentials locally, and set its permissions to `0600`. `.env` is ignored by Git. The systemd unit loads it as a protected credential.

## Run on Ubuntu

```sh
cd /opt/iitg-network-manager
python3 main.py status
sudo systemctl status iitg-network-manager
```

The status command reports `connected`, `portal_required` (when an external request redirects to the portal or returns the portal login form), `portal_reachable` (login page available, auth state unknown), `no_ethernet`, `no_gateway`, `dns_failure`, or `external_service_unavailable`. It never treats a login page alone as proof that the session expired.

## systemd installation

Create the local secrets file from the included template. Edit it on the target PC and enter the portal username/password there; never commit it or pass the password as an argument:

```sh
cp .env.example .env
chmod 0600 .env
${EDITOR:-nano} .env
```

From the project directory, create an unprivileged account and install the project files. The code copy omits `.env`; the next command installs it separately with root-only permissions:

```sh
getent passwd iitg-network >/dev/null || sudo useradd --system --home /nonexistent --shell /usr/sbin/nologin iitg-network
sudo install -d -o root -g root -m 0755 /opt/iitg-network-manager
sudo cp -a main.py config.py auth.py connectivity.py monitor.py portal.py requirements.txt README.md tests systemd .gitignore .env.example /opt/iitg-network-manager/
sudo install -o root -g root -m 0600 .env /opt/iitg-network-manager/.env
sudo chown -R root:root /opt/iitg-network-manager
sudo install -m 0644 systemd/iitg-network-manager.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now iitg-network-manager
```

The monitor logs in once at startup, then sends a GET to the dynamic keepalive URL every 1,500 seconds, 300 seconds before the stated 1,800-second limit. It does not poll connectivity between keepalives. If a keepalive fails, it retries with exponential backoff capped at 15 minutes and logs in again if the portal rejects the session. The keepalive URL and cookies stay in memory and are never logged or written to disk. For a one-shot login test, systemd exposes `.env` through its credential directory:

```sh
sudo systemctl status iitg-network-manager
sudo journalctl -u iitg-network-manager -n 100 --no-pager
cd /opt/iitg-network-manager && sudo -u iitg-network /usr/bin/python3 main.py status
sudo systemd-run --wait --pipe \
  -p LoadCredential=portal-env:/opt/iitg-network-manager/.env \
  /usr/bin/python3 /opt/iitg-network-manager/main.py authenticate
sudo systemctl restart iitg-network-manager
sudo systemctl stop iitg-network-manager
```

## Verification and remaining work

Run unit tests with `python3 -m unittest discover -s tests -v`. Tests use mocks and do not contact the campus portal. A real portal GET and an authorized form POST were independently verified by an HTTP 204 response. After the timer-only build logged in, the monitor measured 25,548 KiB process RSS and 0.000% CPU over a 10-second idle sample. The first periodic keepalive GET is scheduled 1,500 seconds after startup; session expiry recovery, reconnect after reboot, and long-run resource usage remain pending observation.
