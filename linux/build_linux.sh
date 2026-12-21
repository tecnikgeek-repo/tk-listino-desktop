#!/bin/bash
# Crea dist/tk-listino-<versione>-<arch>.deb (Ubuntu 22.04+, Debian 12+). Da eseguire su Linux (Ubuntu di casa o runner di GitHub).
# Uso: bash linux/build_linux.sh
# Usa al massimo METÀ dei processori (JOBS per cambiarlo): con tutti, sul PC di casa la memoria si riempie.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export JOBS="${JOBS:-$(( $(nproc) / 2 > 0 ? $(nproc) / 2 : 1 ))}"  # esportato: dopo taskset nproc vede già la metà
if [ -z "${TK_BUILD_LIMITATA:-}" ] && command -v taskset >/dev/null; then
    export TK_BUILD_LIMITATA=1
    exec nice -n 10 taskset -c "0-$(( JOBS - 1 ))" bash "$0" "$@"
fi
ARCH="$(uname -m)"
PY="${PYTHON:-python3}"
VERSION="$($PY -c "import re;print(re.search(r'VERSION = \"(.+)\"', open('tklistino/__init__.py').read()).group(1))")"
export OMP_THREAD_LIMIT="$JOBS"
echo "== tk-listino $VERSION per Linux ($ARCH), $JOBS processori"

$PY -m venv .venv-linux
# shellcheck disable=SC1091
source .venv-linux/bin/activate
python -m pip install --quiet --upgrade pip
# come sul Mac: niente PyMuPDF (i PDF da importare si leggono con pypdfium2)
python -m pip install --quiet "pyside6-essentials==6.11.*" "pypdfium2==5.14.*" certifi pyinstaller

mkdir -p dist build
echo "== Tesseract (riconoscimento del testo): preso dai pacchetti Ubuntu, non installato"
bash linux/prepara_tesseract.sh build/tesseract
echo "== prova dell'OCR (testo italiano con accenti e prezzi, posizioni delle parole)"
TK_TESSERACT_DIR="$ROOT/build/tesseract" python tests/verifica_ocr.py | tail -n 1

echo "== importazione dal codice (PDF con testo vero e foto di un listino)"
TESTDATI="$(mktemp -d)"
for src in prova.pdf prova.png; do
    TKLISTINO_DATI="$TESTDATI" TK_TESSERACT_DIR="$ROOT/build/tesseract" QT_QPA_PLATFORM=offscreen \
        python run.py --import-test "tests/$src" "dist/import-sorgente-$src.txt" || true
    echo "   $src: $(cat "dist/import-sorgente-$src.txt" 2>/dev/null)"
    grep -q "^OK 3 sezioni" "dist/import-sorgente-$src.txt" || { echo "TEST IMPORTAZIONE $src FALLITO"; exit 1; }
done

echo "== icona"
QT_QPA_PLATFORM=offscreen python -c "
import sys; sys.path.insert(0, '.')
from PySide6.QtWidgets import QApplication
app = QApplication([])
from tklistino.app import render_icon
assert render_icon(512).save('build/tk-listino-512.png')"

bash linux/librerie_x11.sh

echo "== licenze"
python tools_licenze.py "$ROOT/licenze-pacchetto" "$(python -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')" --linux

echo "== programma"
rm -rf build/tk-listino-linux dist/tk-listino
pyinstaller --noconfirm --clean --workpath build/tk-listino-linux linux/tk-listino-linux.spec
[ -f dist/tk-listino/_internal/licenze/COPYING-AGPL-3.0.txt ] || { echo "MANCANO LE LICENZE NEL PACCHETTO"; exit 1; }
if find dist/tk-listino -iname '*mupdf*' | grep -q .; then echo "PyMuPDF NON DEVE STARE NEL PACCHETTO"; exit 1; fi

echo "== pacchetto .deb"
# Tesseract accanto all'eseguibile (tklistino/ocr_linux.py lo cerca lì: /usr/lib/tk-listino/tesseract), con i permessi di esecuzione
cp -a build/tesseract dist/tk-listino/tesseract
mkdir -p build/deb
cat > build/deb/tk-listino.desktop <<'FINE'
[Desktop Entry]
Type=Application
Name=tk-listino
GenericName=Listini prezzi
Comment=Listini con foto, sezioni e prezzi, in PDF o stampati (TecnikGeek)
Exec=tk-listino %U
TryExec=/usr/bin/tk-listino
Icon=tk-listino
Terminal=false
Categories=Office;
Keywords=listino;prezzi;catalogo;pdf;stampa;
MimeType=application/x-tk-listino;
StartupWMClass=tk-listino
FINE
OUT="$(bash linux/crea_deb.sh dist/tk-listino tk-listino "$VERSION" build/deb/tk-listino.desktop build/tk-listino-512.png | tail -n 1)"
[ -f "$OUT" ] || { echo "CREAZIONE DEB FALLITA"; exit 1; }

# le prove partono dal programma installato col .deb (serve sudo senza password: runner di GitHub o Ubuntu di casa)
echo "== installazione del .deb"
sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > build/installa-deb.log 2>&1 || {
    tail -n 20 build/installa-deb.log; echo "INSTALLAZIONE DEL DEB FALLITA"; exit 1; }
PROG=/usr/bin/tk-listino

echo "== selftest (dal programma installato: finestra, PDF, componenti)"
SHOT="$ROOT/dist/selftest-linux-$ARCH.png"
TXT="$ROOT/dist/selftest-linux-$ARCH.txt"
rm -f "$SHOT" "$TXT" "$ROOT/dist/selftest-linux-$ARCH.pdf"
QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" timeout 90 "$PROG" --selftest "$SHOT" || true
[ -f "$SHOT" ] || { echo "SELFTEST FALLITO: il programma non si avvia"; exit 1; }
[ -f "$ROOT/dist/selftest-linux-$ARCH.pdf" ] || { echo "SELFTEST FALLITO: il PDF non viene creato"; exit 1; }
cat "$TXT"; echo
grep -q "^OK" "$TXT" || { echo "SELFTEST FALLITO: componenti mancanti nel pacchetto"; exit 1; }

echo "== importazione dal programma installato (PDF con testo vero e foto con l'OCR incluso)"
for src in prova.pdf prova.png; do
    TKLISTINO_DATI="$TESTDATI" QT_QPA_PLATFORM=offscreen timeout 120 "$PROG" --import-test "$ROOT/tests/$src" \
        "$ROOT/dist/import-linux-$src.txt" || true
    echo "   $src: $(cat "$ROOT/dist/import-linux-$src.txt" 2>/dev/null)"
    grep -q "^OK 3 sezioni" "$ROOT/dist/import-linux-$src.txt" || { echo "TEST IMPORTAZIONE $src FALLITO"; exit 1; }
done
echo "== OCR dal programma installato (Tesseract in /usr/lib/tk-listino/tesseract: testo e posizioni)"
OCR_OUT="$ROOT/dist/ocr-linux-$ARCH.txt"
rm -f "$OCR_OUT"
timeout 90 "$PROG" --ocr-test "$ROOT/tests/ocr-it.png" "$OCR_OUT" || true
python tests/verifica_ocr.py "$OCR_OUT" || { echo "TEST OCR FALLITO"; exit 1; }
rm -rf "$TESTDATI"

bash linux/prova_x11.sh "$OUT" --selftest FOTO

if [ "${SKIP_UPDATE_TEST:-0}" != "1" ]; then
    echo "== test aggiornamento automatico (.deb firmato, installato dal programma)"
    WORK="$(mktemp -d)"
    chmod 755 "$WORK"
    NUOVO="$(DEB_USCITA="$WORK" bash linux/crea_deb.sh dist/tk-listino tk-listino 99.0.0 build/deb/tk-listino.desktop build/tk-listino-512.png | tail -n 1)"
    SHA="$(sha256sum "$NUOVO" | cut -d' ' -f1)"
    SIZE="$(stat -c %s "$NUOVO")"
    MANIFEST="$WORK/tk-listino.json"
    printf '{"version":"99.0.0","notes":["test"],"linux-deb-%s":{"url":"file://%s","sha256":"%s","size":%s}}' \
        "$ARCH" "$NUOVO" "$SHA" "$SIZE" > "$MANIFEST"
    # aggiornamenti firmati: chiave usa e getta solo per questo test (la vera resta sul PC di Pietro)
    read -r SEME PUB <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_FIRMA_SEME_PROVA="$SEME" python mac/firma_aggiornamenti.py firma --slug tk-listino "$MANIFEST"
    export TKLISTINO_DATI="$WORK/dati"
    # prima la prova contraria: manifest firmato con un'altra chiave = rifiutato
    read -r _ ALTRA <<< "$(python mac/firma_aggiornamenti.py prova)"
    TK_AGGIORNAMENTI_PROVA="$ALTRA" "$PROG" --update-test "file://$MANIFEST" --no-relaunch || true
    grep -q "rifiutato" "$TKLISTINO_DATI/update-test.log" || { cat "$TKLISTINO_DATI/update-test.log"; echo "TEST FIRMA FALLITO: accettato con la chiave sbagliata"; exit 1; }
    TK_AGGIORNAMENTI_PROVA="$PUB" TK_DEB_PROVA_SUDO=1 "$PROG" --update-test "file://$MANIFEST" --no-relaunch
    INSTALLATA=""
    for _ in $(seq 1 180); do
        INSTALLATA="$(dpkg-query -W -f='${Version}' tk-listino 2>/dev/null || true)"
        [ "$INSTALLATA" = "99.0.0" ] && grep -q "^fine" "$TKLISTINO_DATI/aggiornamento.log" 2>/dev/null && break
        sleep 1
    done
    cat "$TKLISTINO_DATI/update-test.log" "$TKLISTINO_DATI/aggiornamento.log" 2>/dev/null || true
    unset TKLISTINO_DATI
    [ "$INSTALLATA" = "99.0.0" ] || { echo "TEST AGGIORNAMENTO FALLITO (installata: $INSTALLATA)"; exit 1; }
    sudo -n apt-get install -y -q --allow-downgrades -o DPkg::Lock::Timeout=120 "$OUT" > /dev/null 2>&1
    rm -rf "$WORK"
    echo "   aggiornamento OK (.deb 99.0.0 installato dal programma, firma sbagliata rifiutata)"
fi
# fuori da GitHub (Ubuntu di casa) il pacchetto della prova non resta installato: TK_TIENI_DEB=1 per tenerlo
if [ -z "${GITHUB_ACTIONS:-}" ] && [ "${TK_TIENI_DEB:-0}" != "1" ]; then sudo -n apt-get remove -y -q tk-listino >/dev/null 2>&1 || true; fi
echo "== Pronto $OUT"
