@echo off
title Accedi a Trade Republic
cd /d "%~dp0"
echo.
echo  ACCESSO A TRADE REPUBLIC (solo lettura)
echo  ---------------------------------------
echo  1. Scrivi il tuo numero di telefono, con +39 davanti (es. +393331234567)
echo  2. Scrivi il PIN di Trade Republic (4 cifre). Mentre scrivi non si vede nulla: e' normale.
echo  3. Sul telefono apri l'app Trade Republic e conferma l'accesso
echo     (oppure scrivi qui il codice che ti arriva).
echo  Numero e PIN restano solo su questo computer.
echo.
".venv\Scripts\pytr.exe" login --v2 --store_credentials
if errorlevel 1 (
  echo.
  echo  L'accesso non e' riuscito. Chiudi questa finestra e riprova.
  pause
  exit /b 1
)
echo.
echo  Accesso fatto. Leggo il portafoglio e lo mando al sito...
".venv\Scripts\python.exe" daily.py
echo.
echo  Fatto: da ora si aggiorna da solo ogni 5 minuti quando il computer e' acceso.
pause
