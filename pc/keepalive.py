"""Tiene viva la sessione Trade Republic: la riprende e salva i cookie rinnovati.

Non fa MAI login (nessuna notifica sul telefono). Gira ogni ora e alla ripresa
dalla sospensione / allo sblocco (attivita' pianificata "Patrimonio TR keepalive").
Scrive una riga in data\\keepalive.log con il codice HTTP di ogni chiamata
(solo il codice, mai cookie o dati). Esce con 0 se ok, 1 se la ripresa fallisce.
"""
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import requests

LOG = Path(__file__).resolve().parent / "data" / "keepalive.log"

# Registra (percorso, codice HTTP) di ogni richiesta verso traderepublic.com.
_calls = []
_orig_send = requests.Session.send


def _send_and_record(self, request, **kwargs):
    path = urlsplit(request.url).path
    try:
        r = _orig_send(self, request, **kwargs)
    except Exception as e:  # noqa: BLE001
        if "traderepublic.com" in (urlsplit(request.url).hostname or ""):
            _calls.append((path, type(e).__name__))
        raise
    if "traderepublic.com" in (urlsplit(request.url).hostname or ""):
        _calls.append((path, r.status_code))
    return r


requests.Session.send = _send_and_record

from tr_session import resume  # noqa: E402


def main():
    tr, why = resume()
    http = ", ".join(f"{p} {c}" for p, c in _calls) or "nessuna chiamata"
    msg = "ok: sessione rinnovata e salvata" if tr else f"SERVE_LOGIN: {why}"
    line = f"{datetime.now(ZoneInfo('Europe/Rome')).strftime('%Y-%m-%d %H:%M:%S')} {msg} [HTTP: {http}]"
    print(line)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return 0 if tr else 1


if __name__ == "__main__":
    sys.exit(main())
