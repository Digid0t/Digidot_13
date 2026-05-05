@echo off
REM Acer C110 Pico-Beamer All-in-One.
REM
REM Doppelklick aus dem Projektordner -> startet den Mirror sofort.
REM Beim Schliessen mit X oder Strg+C: das Skript loest sauberen Cleanup
REM aus (POWER_OFF + Interface freigeben), damit der Beamer beim
REM naechsten Start nicht haengt.
REM
REM Defaults:
REM   --power 3   (HIGH-Helligkeit, ggf. Y-Kabel an 2 USB-Ports nutzen)
REM   --fps 15
REM   --quality 70
REM
REM Wer dunkler / sparsamer will: BEAMER.bat editieren oder Argumente
REM beim Aufruf ueberschreiben (`BEAMER.bat --power 1`).

setlocal
cd /d "%~dp0"

REM Wenn der User eigene Argumente uebergibt, die nutzen, sonst Defaults.
if "%~1"=="" (
    set "ARGS=--power 3 --fps 15 --quality 70"
) else (
    set "ARGS=%*"
)

python beamer.py %ARGS%

REM Wenn Skript abnormal endete (Fehler, nicht Strg+C / X), Konsole offen
REM lassen damit User Fehler sehen kann.
if errorlevel 1 (
    echo.
    echo === Fehler aufgetreten. Druecke eine Taste zum Schliessen. ===
    pause >NUL
)
endlocal
