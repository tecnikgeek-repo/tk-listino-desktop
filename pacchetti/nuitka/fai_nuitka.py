"""Windows: compila tk-listino con Nuitka in una cartella (compilato/tk-listino/tk-listino.exe), base del pacchetto per lo Store.

    python -m pip install nuitka -r requirements.txt
    python pacchetti/nuitka/fai_nuitka.py
"""
import glob
import importlib.metadata as m
import os
import re
import shutil
import ssl
import subprocess
import sys

import certifi  # noqa: F401 - se manca una libreria ci si ferma qui
import PySide6
import pypdfium2_raw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FUORI = os.path.join(ROOT, "compilato")
v = re.search(r'VERSION = "(.+)"', open(os.path.join(ROOT, "tklistino", "__init__.py"), encoding="utf-8").read())[1]
shutil.rmtree(FUORI, ignore_errors=True)
subprocess.run([
    sys.executable, "-m", "nuitka", "--standalone", "--msvc=latest", "--assume-yes-for-downloads",
    "--enable-plugin=pyside6", "--include-package=tklistino",
    # PDFium (lettura dei PDF da importare) è una dll accanto al suo pacchetto
    "--include-package=pypdfium2", "--include-package=pypdfium2_raw", "--include-package-data=pypdfium2",
    "--include-package-data=pypdfium2_raw", "--include-data-files=" + os.path.join(os.path.dirname(pypdfium2_raw.__file__), "pdfium.dll") + "=pypdfium2_raw/pdfium.dll",
    "--include-data-dir=assets=assets", "--include-data-dir=tklistino/fonts=tklistino/fonts",
    "--windows-console-mode=disable", "--windows-icon-from-ico=assets/tk-listino.ico",
    "--company-name=TecnikGeek", "--product-name=tk-listino", "--file-description=tk-listino",
    "--copyright=Copyright (C) 2026 Pietro De Filippis (TecnikGeek), AGPL-3.0",
    f"--file-version={v}.0", f"--product-version={v}.0",
    "--output-filename=tk-listino.exe", f"--output-dir={FUORI}", "run.py"], check=True, cwd=ROOT)
d = os.path.join(FUORI, "tk-listino")
os.rename(os.path.join(FUORI, "run.dist"), d)
shutil.rmtree(os.path.join(FUORI, "run.build"), ignore_errors=True)
for c in ("it", "fr", "es", "ru", "zh_CN"):  # testi delle finestre standard di Qt
    shutil.copy(os.path.join(os.path.dirname(PySide6.__file__), "translations", f"qtbase_{c}.qm"), os.path.join(d, "assets"))

# licenze dei componenti inclusi davvero: gli stessi testi del pacchetto ZIP, più Nuitka
shutil.rmtree(os.path.join(d, "licenze"), ignore_errors=True)
subprocess.run([sys.executable, "tools_licenze.py", os.path.join(d, "licenze"), os.path.dirname(os.path.dirname(PySide6.__file__))],
               check=True, cwd=ROOT)
shutil.copy(os.path.join(sys.base_prefix, "LICENSE.txt"), os.path.join(d, "licenze", "Python-LICENSE.txt"))
with open(os.path.join(d, "licenze", "COMPONENTI.txt"), "a", encoding="utf-8") as f:
    f.write(f"\nCompilato con Nuitka {m.version('nuitka')} per il Microsoft Store\n"
            "  Licenza: Apache-2.0 (Apache-2.0.txt)\n  Sorgente: https://github.com/Nuitka/Nuitka\n"
            f"  {ssl.OPENSSL_VERSION}\n")

# Schermi ad alta risoluzione: Nuitka non lo dichiara nell'exe e la certificazione dello Store lo segnala.
exe = os.path.join(d, "tk-listino.exe")
letto = os.path.join(FUORI, "letto.manifest")
mt = max(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\mt.exe"),
         key=lambda p: [int(x) for x in p.split("\\")[-3].split(".")])
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", "-manifest",
                os.path.join(ROOT, "pacchetti", "nuitka", "schermi.manifest"), f"-outputresource:{exe};#1"], check=True)
subprocess.run([mt, "-nologo", f"-inputresource:{exe};#1", f"-out:{letto}"], check=True)
testo = open(letto, encoding="utf-8-sig").read()
os.remove(letto)
assert "PerMonitorV2" in testo and "supportedOS" in testo, "dichiarazione per gli schermi non riuscita"
print("COMPILATO", v, sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) // 1048576, "MB")
