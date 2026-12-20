"""Legge il portafoglio Trade Republic con pytr (solo lettura) e lo invia alla web app.

Gira ogni 5 minuti (attivita pianificata "Patrimonio TR"), installato da "Installa Patrimonio TR.bat".
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from tr_session import resume  # non fa MAI login: solo ripresa della sessione salvata

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
CONFIG = BASE / "config.json"
LOG = DATA / "daily.log"
CSV_PATH = DATA / "portfolio.csv"


def now_rome():
    return datetime.now(ZoneInfo("Europe/Rome")).strftime("%Y-%m-%d %H:%M")


def log(msg):
    DATA.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(ZoneInfo('Europe/Rome')).strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def trim_log(max_lines=2000):
    """Tiene solo le ultime max_lines righe di daily.log (gira ogni 5 minuti)."""
    try:
        if LOG.exists():
            lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            if len(lines) > max_lines:
                LOG.write_text("".join(lines[-max_lines:]), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


POPUP_STAMP = DATA / "last_login_popup.txt"
POPUP_EVERY_S = 2 * 3600
POPUP_TEXT = "Trade Republic chiede di rientrare: fai doppio clic su Accedi Trade Republic sul desktop"


def notify_login_needed():
    """Mostra un avviso (al massimo ogni 2 ore). Solo il messaggio: NON avvia il login."""
    import subprocess
    import time

    try:
        last = float(POPUP_STAMP.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        last = 0.0
    if time.time() - last < POPUP_EVERY_S:
        return
    try:
        POPUP_STAMP.write_text(str(time.time()), encoding="utf-8")
        text = POPUP_TEXT.replace("'", "''")
        ps = (
            "if (Get-Module -ListAvailable BurntToast) { Import-Module BurntToast; "
            f"New-BurntToastNotification -Text 'Patrimonio', '{text}' }} else {{ "
            "(New-Object -ComObject WScript.Shell).Popup("
            f"'{text}', 60, 'Patrimonio', 0x40 + 0x40000) | Out-Null }}"
        )
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        log("avviso SERVE_LOGIN mostrato")
    except Exception as e:  # noqa: BLE001
        log(f"ERRORE avviso: {e}")


def num(s):
    """Converte '1.234,56' / '1234.56' / '1234,56' in float."""
    s = str(s).strip().replace("\u00a0", "").replace(" ", "").replace("\u20ac", "")
    if not s:
        return 0.0
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def read_portfolio(tr):
    """Legge portafoglio e cash con la sessione gia' ripresa (nessun login)."""
    from pytr.portfolio import Portfolio

    if CSV_PATH.exists():
        CSV_PATH.unlink()
    p = Portfolio(tr, lang="it", output=CSV_PATH)
    p.get()  # scrive anche data\portfolio.csv
    cash = float(p.cash[0]["amount"]) if getattr(p, "cash", None) else 0.0
    positions = []
    for pos in sorted(p.positions, key=lambda x: float(x["netValue"]), reverse=True):
        positions.append({
            "isin": pos["instrumentId"],
            "name": pos.get("name", pos["instrumentId"]),
            "qty": round(float(pos["netSize"]), 6),
            "price": round(float(pos["price"]), 4),
            "avgCost": round(float(pos["averageBuyIn"]), 4),
            "value": round(float(pos["netValue"]), 2),
        })
    return cash, positions


def post(url, body):
    r = requests.post(url, json=body, allow_redirects=True, timeout=60)
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, r.text[:300]


def main():
    trim_log()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    url = cfg.get("WEBAPP_URL", "").strip()
    token = cfg.get("TOKEN", "")
    dry = "--dry-run" in sys.argv or not url
    updated = now_rome()
    tr, why = resume()
    if tr is None:
        # Niente login automatico (manderebbe la notifica sul telefono).
        log(f"SERVE_LOGIN: {why} - lancia 'Accedi Trade Republic' dal Desktop")
        body = {"token": token, "status": "SERVE_LOGIN", "updated": updated}
        notify_login_needed()
    else:
        try:
            cash, positions = read_portfolio(tr)
            body = {"token": token, "updated": updated, "status": "ok",
                    "cash": cash, "positions": positions}
            tot = cash + sum(p["value"] for p in positions)
            log(f"letto (sessione ripresa): {len(positions)} posizioni, cash {cash:.2f}, totale {tot:.2f}")
        except Exception as e:  # noqa: BLE001
            msg = str(e) if str(e) else type(e).__name__
            log(f"ERRORE: {msg}")
            body = {"token": token, "status": msg[:200], "updated": updated}
        finally:
            try:
                tr.save_websession()  # salva i cookie rinnovati
            except Exception as e:  # noqa: BLE001
                log(f"ERRORE salvataggio sessione: {e}")
    if dry:
        log("dry-run (WEBAPP_URL vuoto): non invio. Body:\n" + json.dumps({**body, "token": "***"}, ensure_ascii=False, indent=1))
        return 0 if body["status"] in ("ok", "SERVE_LOGIN") else 1
    try:
        code, resp = post(url, body)
        log(f"POST -> HTTP {code}: {resp}")
        if not (isinstance(resp, dict) and resp.get("ok")):
            return 3
    except Exception as e:  # noqa: BLE001
        log(f"ERRORE invio: {e}")
        return 2
    return 0 if body["status"] in ("ok", "SERVE_LOGIN") else 1


if __name__ == "__main__":
    sys.exit(main())
