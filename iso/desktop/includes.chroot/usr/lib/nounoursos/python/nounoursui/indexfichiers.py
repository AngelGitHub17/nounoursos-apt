"""Recherche dans le contenu des fichiers (Alt+Espace) : index local, hors ligne, sans Qt.

On lit le texte des documents de l'utilisateur (texte, PDF, OpenDocument, Office) et même des images
(photos de documents, captures, scans : reconnaissance de texte Tesseract), puis on le range dans une
base SQLite FTS5 dans ~/.local/share/nounoursos/index-fichiers.sqlite. Rien ne quitte l'ordinateur.

Mise à jour incrémentale (date de modification) par nounoursos-index, lancé par un minuteur utilisateur.
"""
import html
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
import zipfile

DONNEES = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "nounoursos")
BASE = os.path.join(DONNEES, "index-fichiers.sqlite")
REGLAGES = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                        "index-fichiers.conf")
DOSSIERS = ["Documents", "Bureau", "Desktop", "Téléchargements", "Downloads", "Images", "Pictures"]
IGNORES = {".git", "node_modules", "__pycache__", ".cache", ".local", ".var", "venv", ".venv", "build", "dist"}
TEXTE = {".txt", ".md", ".csv", ".tsv", ".log", ".json", ".xml", ".html", ".htm", ".ini", ".conf", ".tex",
         ".py", ".php", ".java", ".js", ".sh", ".css", ".yml", ".yaml", ".srt", ".rtf"}
ODF = {".odt", ".ods", ".odp", ".odg"}
OOXML = {".docx": "word/", ".xlsx": "xl/", ".pptx": "ppt/slides/"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
TAILLE_MAX = 40 * 1024 * 1024        # on ne lit pas les fichiers énormes
TEXTE_MAX = 200_000                  # caractères gardés par fichier
OCR_PAR_PASSE = 120                  # la reconnaissance d'images est lente : un peu à chaque passage


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def ouvrir():
    os.makedirs(DONNEES, exist_ok=True)
    db = sqlite3.connect(BASE, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS fichiers (chemin TEXT PRIMARY KEY, mtime REAL, taille INTEGER, "
               "type TEXT, vu REAL)")
    # remove_diacritics 2 : « facture » trouve « Facturé »
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS contenu USING fts5(chemin UNINDEXED, nom, texte, "
               "tokenize = 'unicode61 remove_diacritics 2')")
    return db


def dossiers_suivis():
    maison = os.path.expanduser("~")
    choisis = []
    try:
        with open(REGLAGES, encoding="utf-8") as f:
            choisis = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    except OSError:
        pass
    noms = choisis or DOSSIERS
    return [p for p in (os.path.join(maison, n) if not n.startswith("/") else n for n in noms) if os.path.isdir(p)]


# --- extraction --------------------------------------------------------------------------------
def _xml_texte(donnees):
    t = re.sub(rb"<(text:tab|text:s|w:tab)[^>]*/>", b" ", donnees)
    t = re.sub(rb"</(text:p|text:h|w:p|a:p|row|si)>", b"\n", t)
    t = re.sub(rb"<[^>]+>", b" ", t)
    return html.unescape(t.decode("utf-8", "replace"))


def extraire(chemin, ocr=True):
    """(type, texte) d'un fichier, ou (type, None) si on ne sait pas le lire."""
    ext = os.path.splitext(chemin)[1].lower()
    try:
        if ext in TEXTE:
            with open(chemin, "rb") as f:
                brut = f.read(TEXTE_MAX * 2)
            t = brut.decode("utf-8", "replace")
            if ext in (".html", ".htm", ".xml"):
                t = html.unescape(re.sub(r"<[^>]+>", " ", t))
            return "texte", t
        if ext == ".pdf":
            if not shutil.which("pdftotext"):
                return "pdf", None
            r = subprocess.run(["pdftotext", "-q", "-l", "60", "-enc", "UTF-8", chemin, "-"], capture_output=True,
                               timeout=60)
            t = r.stdout.decode("utf-8", "replace")
            if len(t.strip()) < 20 and ocr:      # PDF scanné : on lit la première page en image
                t = _ocr_pdf(chemin) or t
            return "pdf", t
        if ext in ODF:
            with zipfile.ZipFile(chemin) as z:
                return "document", _xml_texte(z.read("content.xml"))
        if ext in OOXML:
            with zipfile.ZipFile(chemin) as z:
                morceaux = [n for n in z.namelist() if n.startswith(OOXML[ext]) and n.endswith(".xml")
                            and ("document" in n or "sharedStrings" in n or "slide" in n)]
                return "document", "\n".join(_xml_texte(z.read(n)) for n in sorted(morceaux)[:200])
        if ext in IMAGES:
            if not ocr or not shutil.which("tesseract"):
                return "image", None
            r = subprocess.run(["tesseract", chemin, "-", "-l", "fra+eng", "--psm", "3"], capture_output=True,
                               timeout=90)
            return "image", r.stdout.decode("utf-8", "replace")
    except (OSError, zipfile.BadZipFile, KeyError, subprocess.TimeoutExpired, ValueError):
        return "erreur", None
    return None, None


def _ocr_pdf(chemin):
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return ""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", "200", "-l", "2", "-png", chemin, os.path.join(d, "p")],
                       capture_output=True, timeout=90)
        textes = []
        for img in sorted(os.listdir(d)):
            r = subprocess.run(["tesseract", os.path.join(d, img), "-", "-l", "fra+eng"], capture_output=True,
                               timeout=90)
            textes.append(r.stdout.decode("utf-8", "replace"))
        return "\n".join(textes)


def _propre(t):
    t = re.sub(r"[\ue000-\uf8ff\ufffd]", " ", t or "")     # caractères privés des PDF
    return re.sub(r"[ \t\r\f\v]+", " ", t)[:TEXTE_MAX]


# --- indexation --------------------------------------------------------------------------------
def parcourir(racines):
    for racine in racines:
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = [s for s in sous if s not in IGNORES and not s.startswith(".")]
            for n in fichiers:
                if not n.startswith(".") and not n.endswith((".part", ".crdownload", "~")):
                    yield os.path.join(dossier, n)


def indexer(journal=None, ocr_max=OCR_PAR_PASSE, racines=None):
    """Une passe : nouveaux et modifiés lus, disparus retirés. Renvoie des compteurs."""
    db = ouvrir()
    connus = {c: (m, t) for c, m, t in db.execute("SELECT chemin, mtime, taille FROM fichiers")}
    debut = time.time()
    vus, ajoutes, ocr = set(), 0, 0
    for chemin in parcourir(racines or dossiers_suivis()):
        try:
            st = os.stat(chemin)
        except OSError:
            continue
        vus.add(chemin)
        if chemin in connus and connus[chemin] == (st.st_mtime, st.st_size):
            continue
        ext = os.path.splitext(chemin)[1].lower()
        image = ext in IMAGES
        if image and ocr >= ocr_max:
            continue                      # la suite au prochain passage
        nom = os.path.basename(chemin)
        if st.st_size > TAILLE_MAX:
            typ, texte = "gros", None
        else:
            typ, texte = extraire(chemin, ocr=True)
            if image:
                ocr += 1
        db.execute("DELETE FROM contenu WHERE chemin = ?", (chemin,))
        db.execute("INSERT INTO contenu (chemin, nom, texte) VALUES (?, ?, ?)",
                   (chemin, os.path.splitext(nom)[0].replace("_", " ").replace("-", " "), _propre(texte)))
        db.execute("INSERT OR REPLACE INTO fichiers VALUES (?, ?, ?, ?, ?)",
                   (chemin, st.st_mtime, st.st_size, typ or "autre", debut))
        ajoutes += 1
        if journal and ajoutes % 50 == 0:
            journal(f"{ajoutes} fichiers lus…")
        if ajoutes % 200 == 0:
            db.commit()
    disparus = [c for c in connus if c not in vus]
    for c in disparus:
        db.execute("DELETE FROM fichiers WHERE chemin = ?", (c,))
        db.execute("DELETE FROM contenu WHERE chemin = ?", (c,))
    db.commit()
    total = db.execute("SELECT count(*) FROM fichiers").fetchone()[0]
    db.close()
    return {"lus": ajoutes, "retires": len(disparus), "total": total, "images": ocr,
            "duree": round(time.time() - debut, 1)}


def _requete(texte):
    """Texte libre → requête FTS5 sûre : chaque mot doit apparaître (préfixe accepté pour le dernier)."""
    mots = re.findall(r"\w+", sans_accents(texte.lower()))
    mots = [m for m in mots if len(m) > 1 or m.isdigit()][:8]
    if not mots:
        return None
    return " AND ".join(f'"{m}"' for m in mots[:-1]) + (" AND " if len(mots) > 1 else "") + f'"{mots[-1]}"*'


def chercher(texte, limite=12):
    """[{chemin, nom, extrait, type}] du plus pertinent au moins pertinent."""
    q = _requete(texte)
    if not q or not os.path.exists(BASE):
        return []
    db = ouvrir()
    try:
        lignes = db.execute(
            "SELECT c.chemin, snippet(contenu, 2, '«', '»', '…', 12), f.type FROM contenu c "
            "JOIN fichiers f ON f.chemin = c.chemin WHERE contenu MATCH ? "
            "ORDER BY bm25(contenu, 0.0, 6.0, 1.0) LIMIT ?", (q, limite)).fetchall()
    except sqlite3.OperationalError:
        lignes = []
    db.close()
    return [{"chemin": c, "nom": os.path.basename(c), "extrait": re.sub(r"\s+", " ", e or "").strip(), "type": t}
            for c, e, t in lignes if os.path.exists(c)]


def statistiques():
    if not os.path.exists(BASE):
        return {"total": 0, "images": 0, "taille": 0}
    db = ouvrir()
    total = db.execute("SELECT count(*) FROM fichiers").fetchone()[0]
    images = db.execute("SELECT count(*) FROM fichiers WHERE type = 'image'").fetchone()[0]
    db.close()
    return {"total": total, "images": images, "taille": os.path.getsize(BASE)}


def effacer():
    for suffixe in ("", "-wal", "-shm"):
        try:
            os.remove(BASE + suffixe)
        except OSError:
            pass
