"""Rimozione silenziosa della versione installata dal sito, per il passaggio al Microsoft Store (tk_passa_store).

Fa quello che fa «Disinstalla tk-listino.cmd» (scritto da tk_installa.py), ma senza finestre né domande, e non tocca
MAI i dati: la cartella «Listini» accanto ad «app» (listini, impostazioni.json, copie .bak e di recupero) e
%APPDATA%\\tk-listino (benvenuto, consenso alle statistiche) restano dove sono. Si tolgono solo programma,
collegamenti, voce in «App installate», associazione dei file .listino e «App predefinite».

La versione dello Store, al primo avvio, ritrova i listini dal registro (programma dei file .listino o voce di
«App installate») e li copia in Documenti\\tk-listino: per questo le chiavi del registro si tolgono solo dopo
che la copia è avvenuta (al massimo 3 minuti di attesa); se non avviene, resta solo la chiave del programma dei
file .listino, che indica alla versione dello Store dove sono i listini.
"""
import os
import subprocess

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-listino"
# Solo comandi di cmd e reg (niente eseguibili nuovi: Controllo intelligente delle app). Tutto ASCII: i percorsi
# arrivano nelle variabili d'ambiente TK_*, così vanno bene anche con lettere accentate nel nome utente.
SCRIPT = r'''@echo off
setlocal
rem 1. aspetta che tk-listino si chiuda, poi toglie il programma (mai la cartella Listini)
set /a N=0
:programma
ping 127.0.0.1 -n 3 >nul
if exist "%TK_ROOT%\app" rd /s /q "%TK_ROOT%\app" 2>nul
if not exist "%TK_ROOT%\app" goto tolto
set /a N+=1
if %N% LSS 40 goto programma
:tolto
if exist "%TK_ROOT%\app.nuova" rd /s /q "%TK_ROOT%\app.nuova" 2>nul
if exist "%TK_ROOT%\app.vecchia" rd /s /q "%TK_ROOT%\app.vecchia" 2>nul
del /f /q "%TK_ROOT%\Disinstalla tk-listino.cmd" "%TK_ROOT%\Disinstalla tkLISTINO.cmd" 2>nul
del /f /q "%TK_ROOT%\tk-listino.lnk" "%TK_ROOT%\tkLISTINO.lnk" 2>nul
del /f /q "%TK_START%\tk-listino.lnk" "%TK_START%\tkLISTINO.lnk" 2>nul
del /f /q "%TK_DESK%\tk-listino.lnk" "%TK_DESK%\tkLISTINO.lnk" 2>nul
del /f /q "%USERPROFILE%\Desktop\tk-listino.lnk" "%USERPROFILE%\Desktop\tkLISTINO.lnk" 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\tk-listino" /f >nul 2>nul
rem 2. associazione dei file .listino: dopo che la versione dello Store ha copiato i listini in Documenti\tk-listino
if "%TK_ASPETTA%"=="0" goto copiati
set /a N=0
:aspetta
if exist "%TK_DOCS%\tk-listino\impostazioni.json" goto copiati
set /a N+=1
if %N% GEQ 90 goto associazione
ping 127.0.0.1 -n 3 >nul
goto aspetta
:copiati
reg delete "HKCU\Software\Classes\TKLISTINO.Listino" /f >nul 2>nul
:associazione
reg delete "HKCU\Software\Classes\.listino" /f >nul 2>nul
reg delete "HKCU\Software\TecnikGeek\tk-listino" /f >nul 2>nul
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.listino" /f >nul 2>nul
reg delete "HKCU\Software\RegisteredApplications" /v "tk-listino" /f >nul 2>nul
reg delete "HKCU\Software\RegisteredApplications" /v "tkLISTINO" /f >nul 2>nul
rem 3. la cartella del programma si toglie solo se e' vuota (con i listini dentro resta)
rd "%TK_ROOT%\Listini" 2>nul
rd "%TK_ROOT%" 2>nul
(goto) 2>nul & del /f /q "%~f0"
'''


def _cartella_speciale(csidl, ripiego):
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0 and buf.value:
            return buf.value
    except Exception:
        pass
    return ripiego


def _base():
    """Cartella del programma (quella con «app» e «Listini»)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _stessa(a, b):
    return os.path.normcase(os.path.abspath(a)).rstrip("\\") == os.path.normcase(os.path.abspath(b)).rstrip("\\")


def installata():
    """True se questa copia è quella installata (voce in «App installate» che punta a questa cartella);
    False per la copia portatile, che il passaggio non tocca."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
            dove = str(winreg.QueryValueEx(k, "InstallLocation")[0] or "")
    except OSError:
        return False
    return bool(dove) and _stessa(dove, _base())


def togli_in_silenzio():
    """Passaggio al Microsoft Store: come la disinstallazione, ma senza domande né avvisi. I dati restano."""
    if not installata():
        return
    base = _base()
    if not os.path.isfile(os.path.join(base, "app", "python", "pythonw.exe")):
        return
    listini = os.path.join(base, "Listini")
    try:
        da_copiare = any(n.lower().endswith(".listino") or n == "impostazioni.json" for n in os.listdir(listini))
    except OSError:
        da_copiare = False
    utente = os.path.expanduser("~")
    env = dict(os.environ,
               TK_ROOT=base,
               TK_DOCS=_cartella_speciale(0x0005, os.path.join(utente, "Documents")),    # Documenti (anche OneDrive)
               TK_START=_cartella_speciale(0x0002, os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                                                                "Start Menu", "Programs")),
               TK_DESK=_cartella_speciale(0x0010, os.path.join(utente, "Desktop")),       # desktop vero
               TK_ASPETTA="1" if da_copiare else "0")
    tmp = os.environ.get("TEMP") or os.path.expanduser("~")
    script = os.path.join(tmp, "tk-listino-passa-allo-store.cmd")
    with open(script, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write(SCRIPT)
    # riga di comando intera (non una lista): con /s cmd toglie solo le virgolette esterne
    subprocess.Popen(f'cmd.exe /d /s /c ""{script}""', cwd=tmp, env=env,
                     creationflags=0x08000000 | 0x00000008, close_fds=True)  # NO_WINDOW | DETACHED
