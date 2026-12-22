"""Collaudo della versione Store dentro il suo pacchetto: run.py --prova-store <prima|dopo> <cartella>.

Nella cartella servono prova.pdf e ocr-it.png; scrive <fase>.json. Lo usa .github/workflows/store-prova.yml."""
import json
import os
import sys
import traceback


def run(fase, cartella):
    import ssl
    import certifi
    from PySide6.QtGui import QImage
    from PySide6.QtPrintSupport import QPrinterInfo
    from tklistino import VERSION, importer, model, ocr, store, util
    from tklistino.app import MainWindow, runtime_check
    esito = {"fase": fase, "versione": VERSION}

    def prova(nome, f):
        try:
            esito[nome] = f()
        except Exception:
            esito[nome] = "ERRORE " + traceback.format_exc()[-700:]

    prova("da_store", store.da_store)
    prova("id_app", store.id_app)
    prova("eseguibile", store.eseguibile)

    def icona():
        from tklistino import tk_icona_store
        if not tk_icona_store.id_app():
            return False
        p = tk_icona_store.crea("tk-listino-prova", "prova")
        ok = os.path.isfile(p)
        if ok:
            os.remove(p)
        return ok
    prova("icona_desktop", icona)
    prova("runtime", runtime_check)
    prova("certificati", lambda: len(ssl.create_default_context(cafile=certifi.where()).get_ca_certs()) > 50)
    prova("stampanti", lambda: len(QPrinterInfo.availablePrinterNames()))
    dati = util.data_dir()
    esito["dati"] = dati
    prova("cartella_dati", lambda: os.path.basename(dati) == "tk-listino" and "AppData" not in dati)
    s = util.Settings()
    # dati di chi usava già la versione scaricata dal sito: li prepara il workflow prima di installare
    prova("listino_della_versione_zip", lambda: model.load(os.path.join(dati, "Dal sito.listino"))["title"] == "Dal sito")
    prova("impostazione_della_versione_zip", lambda: s.value("prova_zip", "") == "si")
    segno = os.path.join(dati, "prova-store.listino")
    if fase == "prima":
        def scrivi():
            d = model.sample_document()
            d["title"] = "àèìòù"
            model.save(segno, d)
            s.setValue("prova_store", "si")
            return os.path.isfile(segno)
        prova("scrive_dati", scrivi)
    else:
        prova("dati_conservati", lambda: model.load(segno)["title"] == "àèìòù" and s.value("prova_store", "") == "si")

    def salva():
        """Salva un listino in una cartella dell'utente, lo riscrive al suo posto e lo rilegge."""
        p = os.path.join(cartella, "salvato.listino")
        for titolo in ("uno", f"Salvato da Store {fase}"):
            d = model.sample_document()
            d["title"] = titolo
            model.save(p, d)
        return model.load(p)["title"] == f"Salvato da Store {fase}"
    prova("salva_listino", salva)

    def pdf():
        import pypdfium2
        p = os.path.join(cartella, f"listino-{fase}.pdf")
        w = MainWindow(s)
        w.load_document(model.sample_document(), "")
        w.write_pdf(p)
        d = pypdfium2.PdfDocument(p)
        try:
            return "ARISTON" in d[0].get_textpage().get_text_range()
        finally:
            d.close()
    prova("pdf", pdf)

    def importa(nome):
        sezioni, righe = importer.summary(importer.import_file(os.path.join(cartella, nome)))
        esito["letto_" + nome] = f"{sezioni} sezioni, {righe} righe"
        return righe > 0
    prova("importa_pdf", lambda: importa("prova.pdf"))
    prova("importa_foto", lambda: importa("ocr-it.png"))

    def leggi():
        righe = ocr.recognize([QImage(os.path.join(cartella, "ocr-it.png"))])[0]
        esito["ocr_testo"] = " ".join(t for r in righe for t, _ in r)[:200]
        return "Cornetto" in esito["ocr_testo"]
    prova("ocr", leggi)
    with open(os.path.join(cartella, fase + ".json"), "w", encoding="utf-8") as fh:
        json.dump(esito, fh, ensure_ascii=False, indent=1)
    sys.stdout and sys.stdout.flush()
    os._exit(0)
