"""Riprende la sessione web Trade Republic salvata, SENZA mai fare un nuovo login.

Un nuovo login (che manda la notifica "conferma accesso" sul telefono) avviene solo
lanciando a mano "Accedi Trade Republic.bat" sul Desktop (pytr login --v2).
"""
import os
import sys

# Con pythonw non c'e' console: evita errori di print/logging.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from pytr.api import TradeRepublicApi  # noqa: E402


def resume():
    """Ritorna (tr, None) se la sessione salvata e' valida, altrimenti (None, motivo).

    Non chiama mai initiate_weblogin(): nessuna notifica sul telefono.
    """
    try:
        # Legge telefono/PIN dal file credenziali di pytr (come pytr.account.login).
        tr = TradeRepublicApi(save_cookies=True, use_v2_login=True)
    except ValueError as e:
        return None, f"credenziali mancanti: {e}"
    try:
        ok = tr.resume_websession()
    except Exception as e:  # noqa: BLE001  (es. file cookie corrotto)
        return None, f"ripresa sessione fallita: {type(e).__name__}: {e}"
    if not ok:
        return None, "sessione scaduta"
    # resume_websession ha appena rinnovato i cookie (GET /auth/web/session): salvali.
    tr.save_websession()
    return tr, None
