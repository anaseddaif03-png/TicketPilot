# -*- coding: utf-8 -*-
"""
INGEST MULTI-CLIENTS — TICKETPILOT
CLIENT_A · CLIENT_B · CLIENT_C

Formats : PDF · Excel · Word · TXT · CSV · MP4 · AVI · MKV · MOV
"""

import os
import re
from pathlib import Path
from langchain_core.documents import Document

CLIENTS   = ["CLIENT_A", "CLIENT_B", "CLIENT_C"]
DATA_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

EXT_PDF   = {".pdf"}
EXT_EXCEL = {".xlsx", ".xls"}
EXT_WORD  = {".docx", ".doc"}
EXT_TEXT  = {".txt", ".csv", ".md"}
EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".wmv"}
EXT_ALL   = EXT_PDF | EXT_EXCEL | EXT_WORD | EXT_TEXT | EXT_VIDEO

# Fichiers à ignorer (temporaires, système)
IGNORE_PREFIXES = ("~$", "._", ".DS_Store", "Thumbs.db")


# ══════════════════════════════════════════════════════════════
# NETTOYAGE
# ══════════════════════════════════════════════════════════════
def nettoyer_texte(texte: str) -> str:
    texte = re.sub(r'\s+', ' ', texte)
    texte = re.sub(r'[^\w\s\u00C0-\u017E.,;:!?()\-/\'\"\\n]', '', texte)
    return texte.strip()


def chunker(texte: str, taille: int = 500, overlap: int = 50) -> list:
    mots   = texte.split()
    chunks = []
    i      = 0
    while i < len(mots):
        chunk = " ".join(mots[i:i + taille])
        if chunk.strip():
            chunks.append(chunk)
        i += taille - overlap
    return chunks


# ══════════════════════════════════════════════════════════════
# LECTEURS
# ══════════════════════════════════════════════════════════════
def lire_pdf(chemin: str) -> str:
    try:
        import fitz
        texte = ""
        with fitz.open(chemin) as pdf:
            for page in pdf:
                texte += page.get_text()
        return nettoyer_texte(texte)
    except Exception as e:
        print(f"     ⚠️  PDF {os.path.basename(chemin)} : {e}")
        return ""


def lire_excel(chemin: str) -> str:
    try:
        import pandas as pd
        # Ignorer les fichiers trop lourds
        taille_mb = os.path.getsize(chemin) / (1024 * 1024)
        if taille_mb > 15:
            print(f"     ⏭️  Excel trop lourd ({taille_mb:.1f}MB) — ignoré")
            return ""

        xl   = pd.ExcelFile(chemin)
        tout = []
        for sheet in xl.sheet_names:
            try:
                df = xl.parse(sheet, nrows=300).fillna("").astype(str)
                lignes = [" | ".join(str(c) for c in df.columns.tolist())]
                for _, row in df.iterrows():
                    ligne = " | ".join(v.strip() for v in row.values if v.strip())
                    if ligne:
                        lignes.append(ligne)
                if lignes:
                    tout.append(f"[Feuille: {sheet}]\n" + "\n".join(lignes))
            except Exception:
                continue
        return nettoyer_texte("\n\n".join(tout))
    except Exception as e:
        print(f"     ⚠️  Excel {os.path.basename(chemin)} : {e}")
        return ""


def lire_word(chemin: str) -> str:
    try:
        from docx import Document as DocxDoc
        doc   = DocxDoc(chemin)
        lignes = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cell_texts = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if cell_texts:
                    lignes.append(cell_texts)
        return nettoyer_texte("\n".join(lignes))
    except Exception as e:
        print(f"     ⚠️  Word {os.path.basename(chemin)} : {e}")
        return ""


def lire_texte(chemin: str) -> str:
    for enc in ["utf-8", "latin-1", "cp1252"]:
        try:
            with open(chemin, "r", encoding=enc) as f:
                return nettoyer_texte(f.read())
        except (UnicodeDecodeError, Exception):
            continue
    return ""


def lire_video(chemin: str) -> str:
    """
    Transcrit une vidéo via Whisper.
    Utilise le chemin absolu pour éviter les erreurs avec espaces.
    """
    try:
        import whisper

        # Chemin absolu obligatoire pour Whisper sur Windows
        chemin_abs = os.path.abspath(chemin)

        if not os.path.isfile(chemin_abs):
            print(f"     ⚠️  Vidéo introuvable : {chemin_abs}")
            return ""

        taille_mb = os.path.getsize(chemin_abs) / (1024 * 1024)
        print(f"     🎬 Transcription : {os.path.basename(chemin_abs)} ({taille_mb:.0f}MB)...")

        # Utiliser le modèle "tiny" pour les vidéos > 100MB (plus rapide)
        model_name = "tiny" if taille_mb > 100 else "base"
        model      = whisper.load_model(model_name)

        result = model.transcribe(
            chemin_abs,
            language = "fr",
            fp16     = False,
            verbose  = False,
        )
        texte = result.get("text", "").strip()

        if texte:
            print(f"     ✅ Transcription OK ({len(texte)} chars)")
            return nettoyer_texte(texte)
        else:
            print(f"     ⚠️  Transcription vide")
            return ""

    except ImportError:
        print(f"     ⚠️  Whisper non installé — pip install openai-whisper")
        return ""
    except Exception as e:
        print(f"     ⚠️  Vidéo {os.path.basename(chemin)} : {e}")
        return ""


def lire_fichier(chemin: str) -> str:
    ext = Path(chemin).suffix.lower()
    if ext in EXT_PDF:    return lire_pdf(chemin)
    if ext in EXT_EXCEL:  return lire_excel(chemin)
    if ext in EXT_WORD:   return lire_word(chemin)
    if ext in EXT_TEXT:   return lire_texte(chemin)
    if ext in EXT_VIDEO:  return lire_video(chemin)
    return ""


# ══════════════════════════════════════════════════════════════
# INDEXATION PAR CLIENT
# ══════════════════════════════════════════════════════════════
def prepare_data_client(client: str) -> list:
    dossier = os.path.join(DATA_ROOT, client)
    if not os.path.exists(dossier):
        print(f"  ⚠️  Dossier introuvable : {dossier}")
        return []

    print(f"\n  📂 Indexation client : {client}")

    fichiers = []
    for root, dirs, files in os.walk(dossier):
        # Ignorer les dossiers cachés
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            # Ignorer fichiers temporaires
            if any(fname.startswith(p) for p in IGNORE_PREFIXES):
                continue
            ext = Path(fname).suffix.lower()
            if ext in EXT_ALL:
                fichiers.append(os.path.join(root, fname))

    print(f"     {len(fichiers)} fichier(s) trouvé(s)")

    documents = []
    for chemin in fichiers:
        fname = os.path.basename(chemin)
        ext   = Path(chemin).suffix.lower()
        print(f"     📄 {fname}")

        texte = lire_fichier(chemin)
        if not texte or len(texte) < 30:
            continue

        for chunk in chunker(texte, taille=500, overlap=50):
            documents.append(Document(
                page_content = chunk,
                metadata     = {
                    "client"  : client,
                    "fichier" : fname,
                    "chemin"  : chemin,
                    "type"    : ext.lstrip("."),
                    "source"  : f"{client}/{fname}",
                }
            ))

    print(f"     ✅ {len(documents)} chunks générés pour {client}")
    return documents


def prepare_data(clients: list = None) -> list:
    if clients is None:
        clients = CLIENTS
    tous = []
    for client in clients:
        tous.extend(prepare_data_client(client))
    print(f"\n  📊 Total global : {len(tous)} chunks ({', '.join(clients)})")
    return tous


def prepare_data_for(client: str) -> list:
    if client not in CLIENTS:
        print(f"❌ Client inconnu : {client}")
        return []
    return prepare_data_client(client)


if __name__ == "__main__":
    from collections import Counter
    docs = prepare_data()
    rep  = Counter(d.metadata["client"] for d in docs)
    print("\n📊 Répartition :")
    for cl, cnt in rep.items():
        print(f"   {cl:12s} : {cnt} chunks")
