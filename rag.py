# -*- coding: utf-8 -*-
"""
TicketPilot — RAG multi-clients
Recherche FAISS filtrée par client + génération de procédures avec Mistral.
"""

import os
import sys
import re
import datetime
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from mistralai import Mistral
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════
# CONFIGURATION
# ══════════════════════════════════════════════════════════════
VECTORSTORE_PATH = "vectorstore"
EMBEDDING_MODEL  = "sentence-transformers/all-MiniLM-L6-v2"
OUTPUT_DIR       = "procedures_generees"
CLIENTS          = ["CLIENT_A", "CLIENT_B", "CLIENT_C"]

mistral_client   = Mistral(api_key=os.getenv("MISTRAL_API_KEY"))

# ══════════════════════════════════════════════════════════════
# EMBEDDING — chargé une seule fois
# ══════════════════════════════════════════════════════════════
_embeddings_cache = None

def get_embeddings() -> HuggingFaceEmbeddings:
    global _embeddings_cache
    if _embeddings_cache is None:
        _embeddings_cache = HuggingFaceEmbeddings(
            model_name    = EMBEDDING_MODEL,
            model_kwargs  = {"device": "cpu"},
            encode_kwargs = {"normalize_embeddings": True}
        )
    return _embeddings_cache


# ══════════════════════════════════════════════════════════════
# VECTORSTORE — chargé une seule fois en mémoire
# ══════════════════════════════════════════════════════════════
_vectorstore_cache = None

def load_vectorstore() -> FAISS:
    global _vectorstore_cache
    if _vectorstore_cache is not None:
        return _vectorstore_cache
    if not os.path.exists(VECTORSTORE_PATH):
        raise FileNotFoundError(
            "❌ Base vectorielle introuvable.\n"
            "   Lance : python rag.py --build"
        )
    _vectorstore_cache = FAISS.load_local(
        VECTORSTORE_PATH,
        get_embeddings(),
        allow_dangerous_deserialization=True
    )
    return _vectorstore_cache


def invalidate_cache():
    """Vider le cache après un rebuild."""
    global _vectorstore_cache
    _vectorstore_cache = None


# ══════════════════════════════════════════════════════════════
# BUILD VECTORSTORE
# ══════════════════════════════════════════════════════════════
def build_vectorstore(clients: list = None) -> None:
    from ingest import prepare_data
    if clients is None:
        clients = CLIENTS

    print(f"\n🏗️  Construction base vectorielle — {', '.join(clients)}\n")
    chunks = prepare_data(clients)

    if not chunks:
        print("❌ Aucun chunk disponible.")
        return

    vectorstore = FAISS.from_documents(chunks, get_embeddings())
    vectorstore.save_local(VECTORSTORE_PATH)
    invalidate_cache()

    from collections import Counter
    rep = Counter(c.metadata.get("client","?") for c in chunks)
    print(f"\n✅ Base créée — {len(chunks)} chunks total")
    for client, count in rep.items():
        print(f"   {client:12s} : {count} chunks")


def rebuild_client(client: str) -> None:
    """Reindexe un seul client sans toucher aux autres."""
    from ingest import prepare_data_for

    print(f"\n🔄 Rebuild client : {client}")

    if os.path.exists(VECTORSTORE_PATH):
        vs = FAISS.load_local(
            VECTORSTORE_PATH, get_embeddings(),
            allow_dangerous_deserialization=True
        )
        ids_to_delete = [
            doc_id for doc_id, doc in vs.docstore._dict.items()
            if doc.metadata.get("client") == client
        ]
        if ids_to_delete:
            vs.delete(ids_to_delete)
            print(f"   🗑️  {len(ids_to_delete)} anciens chunks supprimés")
    else:
        vs = None

    new_chunks = prepare_data_for(client)
    if not new_chunks:
        print(f"❌ Aucun fichier trouvé pour {client}")
        return

    if vs:
        vs.add_documents(new_chunks)
    else:
        vs = FAISS.from_documents(new_chunks, get_embeddings())

    vs.save_local(VECTORSTORE_PATH)
    invalidate_cache()
    print(f"✅ {client} : {len(new_chunks)} chunks indexés")


# ══════════════════════════════════════════════════════════════
# DÉTECTION MESSAGES INFORMELS
# ══════════════════════════════════════════════════════════════
_SALUTATIONS = [
    "bonjour", "bonsoir", "salut", "hello", "hi", "hey", "coucou",
    "good morning", "good afternoon", "good evening"
]
_REMERCIEMENTS = [
    "merci", "thanks", "thank you", "super", "parfait", "excellent",
    "nickel", "génial", "bravo", "très bien", "bien reçu"
]
_AUREVOIR = [
    "au revoir", "bye", "ciao", "à bientôt", "bonne journée",
    "bonne soirée", "goodbye", "see you"
]
_ETATAME = [
    "ça va", "ca va", "comment tu vas", "comment vas-tu",
    "how are you", "tu vas bien"
]
_TOUS = _SALUTATIONS + _REMERCIEMENTS + _AUREVOIR + _ETATAME


def est_message_informel(texte: str) -> bool:
    """Détecte si le message est une salutation ou message court non-technique."""
    t = texte.lower().strip()
    # Message très court (< 7 mots) et contient un mot informel
    if len(t.split()) <= 6:
        return any(m in t for m in _TOUS)
    return False


def repondre_informel(texte: str) -> str:
    """Génère une réponse naturelle et chaleureuse."""
    t = texte.lower().strip()

    if any(m in t for m in _SALUTATIONS):
        return (
            "👋 Bonjour ! Je suis TicketPilot, votre assistant Cegid Y2.\n\n"
            "Je suis là pour vous aider à résoudre vos incidents et questions sur CEGID Y2.\n\n"
            "Comment puis-je vous aider aujourd'hui ?"
        )
    if any(m in t for m in _REMERCIEMENTS):
        return (
            "😊 Avec grand plaisir ! C'est pour ça que je suis là.\n\n"
            "N'hésitez pas si vous avez d'autres questions ou incidents à traiter !"
        )
    if any(m in t for m in _AUREVOIR):
        return (
            "👋 Au revoir ! Bonne continuation.\n\n"
            "N'hésitez pas à revenir si vous avez des incidents ou questions sur CEGID Y2. "
            "Je suis disponible 24h/24 😊"
        )
    if any(m in t for m in _ETATAME):
        return (
            "Je suis pleinement opérationnel et prêt à traiter vos tickets ! 💪\n\n"
            "Et vous, comment puis-je vous aider aujourd'hui ?"
        )
    return (
        "Je vous écoute ! Décrivez-moi votre incident ou posez-moi votre question "
        "sur CEGID Y2 et je vous génère une procédure détaillée."
    )


# ══════════════════════════════════════════════════════════════
# EXTRACTION MOTS CLÉS
# ══════════════════════════════════════════════════════════════
def extraire_mots_cles(texte: str) -> str:
    mots_vides = {
        "le","la","les","un","une","des","du","de","et","est","en",
        "au","aux","ce","se","ne","pas","que","qui","sur","dans","par",
        "pour","avec","sans","the","a","an","is","in","to","of","or",
        "but","not","are","was","has","have","been","be","at","by","this"
    }
    mots = texte.lower().split()
    cles = [m for m in mots if len(m) > 3 and m not in mots_vides]
    return " ".join(cles[:25])


# ══════════════════════════════════════════════════════════════
# RECHERCHE FAISS — filtrée par client
# ══════════════════════════════════════════════════════════════
def rechercher_faiss(ticket: str, client: str, k: int = 6) -> list:
    print(f"  📂 Recherche base locale [{client}]...")
    vectorstore = load_vectorstore()

    requetes  = [ticket, ticket[:200], extraire_mots_cles(ticket)]
    tous_docs = []
    ids_vus   = set()

    for requete in requetes:
        if not requete.strip():
            continue
        docs = vectorstore.similarity_search(requete, k=k * 3)
        for doc in docs:
            if doc.metadata.get("client", "") == client:
                cle = doc.page_content[:80]
                if cle not in ids_vus:
                    ids_vus.add(cle)
                    tous_docs.append(doc)
            if len(tous_docs) >= k:
                break

    resultat = tous_docs[:k]
    print(f"     → {len(resultat)} document(s) pertinent(s) trouvé(s)")
    return resultat


# ══════════════════════════════════════════════════════════════
# CONSULTATION DOCS CEGID
# ══════════════════════════════════════════════════════════════
def consulter_cegid_docs(ticket: str, client: str) -> str:
    print(f"  🌐 Consultation documentation CEGID Y2 [{client}]...")
    try:
        response = mistral_client.chat.complete(
            model    = "mistral-large-latest",
            messages = [
                {
                    "role": "system",
                    "content": (
                        f"Tu es une base de connaissances CEGID ERP Y2 exhaustive "
                        f"spécialisée pour le client {client}. "
                        "Fournis les chemins de navigation EXACTS au format : "
                        "FO/BO → Module → Menu → Action."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Client : {client}\n"
                        f"Problème : {ticket[:400]}\n\n"
                        f"Donne-moi :\n"
                        f"1. Les chemins de navigation exacts (FO ou BO)\n"
                        f"2. Les paramètres et champs concernés\n"
                        f"3. Les étapes de résolution standard\n"
                        f"4. Les erreurs fréquentes liées à ce problème"
                    )
                }
            ],
            max_tokens  = 500,
            temperature = 0.05
        )
        contenu = response.choices[0].message.content.strip()
        print(f"     → Documentation récupérée ({len(contenu)} chars)")
        return contenu
    except Exception as e:
        print(f"     ⚠️  Erreur consultation : {e}")
        return ""


# ══════════════════════════════════════════════════════════════
# DÉTECTION TYPE DE TICKET
# ══════════════════════════════════════════════════════════════
def detecter_type(ticket: str) -> str:
    t = ticket.lower()
    mots_incident = [
        "erreur","error","bug","anomalie","bloqué","impossible",
        "ne fonctionne","ne peut pas","problème","incident",
        "échoue","crash","ne s'ouvre","message d'erreur","failed",
        "cannot","unable","wrong","incorrect","invalid"
    ]
    mots_question = [
        "comment","où","raccourci","version","nouveau","différence",
        "c'est quoi","explication","aide","navigation","how","where",
        "what","explain","guide","procedure","configurer","paramétrer"
    ]
    est_incident = any(m in t for m in mots_incident)
    est_question = any(m in t for m in mots_question)

    if est_incident and not est_question:
        return "incident"
    elif est_question and not est_incident:
        return "question"
    else:
        return "mixte"


# ══════════════════════════════════════════════════════════════
# GÉNÉRATION DE LA PROCÉDURE
# ══════════════════════════════════════════════════════════════
def generer_procedure(ticket: str, contexte_local: str,
                      contexte_cegid: str, type_ticket: str,
                      client: str) -> str:

    a_local = len(contexte_local.strip()) > 50
    a_cegid = len(contexte_cegid.strip()) > 50

    system_prompt = f"""Tu es un consultant senior CEGID ERP Y2 TMA.
Tu traites des tickets pour le client {client}.
Tu rédiges des procédures professionnelles, claires et immédiatement utilisables.

═══════════════════════════════════════════════
RÈGLE CRITIQUE — CHEMINS DE NAVIGATION
═══════════════════════════════════════════════
Les chemins de navigation (📍 Chemin : BO/FO → ...) sont la partie la plus sensible.
Une erreur de chemin rend la procédure inutilisable.

RÈGLES STRICTES sur les chemins :
1. Utilise UNIQUEMENT les chemins qui apparaissent textuellement dans la documentation fournie
2. Si un chemin exact n'est PAS dans la documentation → écris : 📍 Chemin : À confirmer dans l'environnement {client}
3. INTERDIT d'inventer, déduire ou extrapoler des chemins même si tu "connais" CEGID Y2
4. INTERDIT d'écrire un chemin plausible qui n'est pas explicitement cité dans les sources
5. Si tu n'es pas sûr à 100% qu'un chemin existe tel quel → 📍 Chemin : À confirmer dans l'environnement {client}

Exemples de chemins INTERDITS (inventés) :
❌ BO → Gestion Commerciale → Livraisons → Suivi des livraisons
❌ FO → Caisse → Paramètres → Configuration taxes

Exemples de chemins AUTORISÉS (issus de documentation) :
✅ Tout chemin copié mot pour mot depuis les sources fournies
✅ 📍 Chemin : À confirmer dans l'environnement {client}

═══════════════════════════════════════════════
STYLE ET FORMAT — RÈGLES ABSOLUES
═══════════════════════════════════════════════
- INTERDIT : #, ##, ###, **, *, __, _ (aucun Markdown)
- AUTORISÉ : emojis de section 🔍 🛠️ ⚠️ 🧪 📞 et emojis d'étape 📍 ▶️ ✔️ ✏️
- Rédige comme un document Word professionnel sans aucun symbole de formatage
- Chaque titre de section s'écrit UNIQUEMENT avec l'emoji suivi du texte :
    🔍 Diagnostic
    🛠️ Procédure de résolution
    ⚠️ Points d'attention
    🧪 Validation finale
    📞 Escalade si non résolu

STRUCTURE OBLIGATOIRE :

🔍 Diagnostic
Analyse la cause probable en 2-3 phrases basée sur la documentation fournie.
Si la documentation ne couvre pas le sujet, dis-le explicitement.

🛠️ Procédure de résolution

Étape 1 — [Titre court et actionnable]
Une phrase d'introduction expliquant l'objectif.
📍 Chemin : [Issu des sources OU "À confirmer dans l'environnement {client}"]
▶️ Action : Description précise avec noms exacts des champs issus de la documentation.
✔️ Résultat attendu : Ce que l'utilisateur doit voir.

⚠️ Points d'attention
Liste de 3 à 5 précautions concrètes issues de la documentation.

🧪 Validation finale
Comment confirmer que le problème est résolu.

📞 Escalade si non résolu
Informations à collecter et niveaux d'escalade.

RÈGLES ABSOLUES :
1. Termine TOUJOURS avec les 5 sections complètes
2. Ne jamais s'arrêter au milieu d'une section
3. Répondre uniquement en français
4. Si la documentation ne contient pas l'information → dis-le clairement, n'invente pas
5. Les chemins de navigation sont sacrés — jamais inventés, jamais déduits"""

    if type_ticket == "incident":
        instruction = (
            f"Génère une procédure de résolution d'incident complète pour {client}. "
            "Chaque étape doit avoir chemin FO/BO, action détaillée et résultat attendu."
        )
    elif type_ticket == "question":
        instruction = (
            f"Réponds à cette question CEGID Y2 pour {client} "
            "avec une explication claire et les chemins FO/BO exacts."
        )
    else:
        instruction = (
            f"Analyse la demande pour {client} et génère une procédure complète "
            "avec chemins FO/BO, points d'attention et validation."
        )

    if a_local or a_cegid:
        user_prompt = (
            f"CLIENT : {client}\n{'='*50}\n\n"
            f"Historique tickets {client} :\n"
            f"{contexte_local if a_local else 'Aucun historique similaire.'}\n\n"
            f"Documentation CEGID Y2 :\n"
            f"{contexte_cegid if a_cegid else 'Non disponible.'}\n\n"
            f"{'='*50}\nTICKET\n{'='*50}\n\n{ticket}\n\n"
            f"{'='*50}\nCONSIGNE : {instruction}\n\n"
            f"Rédige sans aucun Markdown. Termine avec les 5 sections."
        )
    else:
        user_prompt = (
            f"CLIENT : {client}\n\nTICKET\n{'='*50}\n\n{ticket}\n\n{'='*50}\n\n"
            f"Génère une procédure d'investigation complète sans Markdown. "
            f"Termine avec les 5 sections obligatoires."
        )

    response = mistral_client.chat.complete(
        model       = "mistral-large-latest",
        messages    = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt}
        ],
        max_tokens  = 4000,
        temperature = 0.05
    )

    reponse = response.choices[0].message.content.strip()
    reponse = re.sub(r'\n---\n[✅📌⚠️]\s*\*Source.*?\*\s*$', '', reponse, flags=re.DOTALL)
    reponse = reponse.strip()

    if a_local and a_cegid:
        footer = f"\n\nSources : Historique {client} + Connaissances générales du modèle (à vérifier)"
    elif a_local:
        footer = f"\n\nSource : Historique {client}"
    elif a_cegid:
        footer = "\n\nSource : Connaissances générales du modèle (à vérifier)"
    else:
        footer = f"\n\nProcédure générée par expertise CEGID Y2 — Client : {client}"

    return reponse + footer


# ══════════════════════════════════════════════════════════════
# ANALYSER UN TICKET — FONCTION PRINCIPALE
# ══════════════════════════════════════════════════════════════
def analyser_ticket(titre: str, description: str, client: str = "CLIENT_A") -> dict:
    """
    Analyse un ticket ou répond à un message conversationnel.
    Args:
        titre       : Titre du ticket ou message
        description : Description ou même message
        client      : CLIENT_A / CLIENT_B / CLIENT_C
    """
    if client not in CLIENTS:
        client = "CLIENT_A"

    # ── Détection message informel — réponse instantanée ──
    texte_complet = f"{titre} {description}".strip()
    if est_message_informel(titre) or est_message_informel(texte_complet):
        print(f"\n💬 Message conversationnel détecté — réponse directe")
        return {
            "titre"      : titre,
            "description": description,
            "procedure"  : repondre_informel(titre),
            "sources"    : [],
            "type"       : "conversation",
            "client"     : client,
        }

    ticket = f"Titre : {titre}\n\nDescription : {description}"

    print(f"\n{'═'*60}")
    print(f"🎫 ANALYSE TICKET [{client}]...\n")

    # Sources locales
    docs_locaux    = rechercher_faiss(ticket, client=client, k=6)
    contexte_local = ""
    sources        = []

    for i, doc in enumerate(docs_locaux):
        extrait  = doc.page_content[:350].strip()
        fichier  = doc.metadata.get("fichier", "inconnu")
        type_doc = doc.metadata.get("type", "")
        contexte_local += f"[Réf {i+1} — {fichier} ({type_doc})]\n{extrait}\n\n"
        sources.append(fichier)

    contexte_cegid = consulter_cegid_docs(ticket, client)
    type_ticket    = detecter_type(ticket)

    print(f"\n  📊 Analyse :")
    print(f"     Client        : {client}")
    print(f"     Type détecté  : {type_ticket.upper()}")
    print(f"     Data locale   : {'✅' if contexte_local.strip() else '❌'}")
    print(f"     Docs CEGID    : {'✅' if contexte_cegid.strip() else '❌'}")
    print(f"\n  🤖 Génération procédure...")

    procedure = generer_procedure(
        ticket         = ticket,
        contexte_local = contexte_local,
        contexte_cegid = contexte_cegid,
        type_ticket    = type_ticket,
        client         = client
    )

    return {
        "titre"      : titre,
        "description": description,
        "procedure"  : procedure,
        "sources"    : list(dict.fromkeys(sources)),
        "type"       : type_ticket,
        "client"     : client,
    }


# ══════════════════════════════════════════════════════════════
# SAUVEGARDER
# ══════════════════════════════════════════════════════════════
def sauvegarder_procedure(resultat: dict) -> str:
    client = resultat.get("client", "CLIENT_A")
    dossier = os.path.join(OUTPUT_DIR, client)
    os.makedirs(dossier, exist_ok=True)

    ts    = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe  = "".join(
        c for c in resultat.get("titre","") if c.isalnum() or c in " -_"
    ).strip().replace(" ", "_")[:50]
    chemin = os.path.join(dossier, f"{ts}_{safe}.txt")

    sep = "═" * 60
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(f"{sep}\n  PROCÉDURE — TICKETPILOT\n")
        f.write(f"  Client : {client}\n{sep}\n\n")
        f.write(f"Date  : {datetime.datetime.now().strftime('%d/%m/%Y à %H:%M')}\n")
        f.write(f"Type  : {resultat.get('type','?').upper()}\n")
        f.write(f"Titre : {resultat.get('titre','')}\n\n{sep}\n\n")
        f.write(f"{resultat.get('procedure','')}\n\n{sep}\n\nSources :\n")
        for src in resultat.get("sources", []):
            f.write(f"  · {src}\n")
        f.write(f"\n{sep}\nGénéré par TicketPilot\n")

    return chemin


# ══════════════════════════════════════════════════════════════
# MODE INTERACTIF TERMINAL
# ══════════════════════════════════════════════════════════════
def mode_interactif():
    print("\n" + "╔" + "═"*58 + "╗")
    print("║" + "  🤖 TICKETPILOT".center(58) + "║")
    print("║" + f"  Clients : {', '.join(CLIENTS)}".center(58) + "║")
    print("╚" + "═"*58 + "╝")
    print("\n  Tape 'quitter' | 'rebuild' | 'rebuild CLIENT_A'\n")

    if not os.path.exists(VECTORSTORE_PATH):
        print("⚠️  Base vectorielle introuvable.")
        rep = input("  Construire maintenant ? (o/n) : ").strip().lower()
        if rep == "o":
            build_vectorstore()
        else:
            print("❌ Impossible de continuer.")
            return

    while True:
        print("\n" + "─"*60)
        print("  Clients : " + " | ".join(f"{i+1}.{c}" for i,c in enumerate(CLIENTS)))
        choix = input("  Client (1-3) : ").strip()
        try:
            client = CLIENTS[int(choix) - 1]
        except (ValueError, IndexError):
            client = "CLIENT_A"
        print(f"  ✅ {client}")

        titre = input("\n  📌 Titre / Message\n  > ").strip()
        if titre.lower() == "quitter":
            break
        if titre.lower() == "rebuild":
            build_vectorstore()
            continue
        if titre.lower().startswith("rebuild "):
            cl = titre.split(" ", 1)[1].upper()
            rebuild_client(cl)
            continue

        # Message informel → réponse directe
        if est_message_informel(titre):
            print(f"\n💬 {repondre_informel(titre)}")
            continue

        print("\n  📝 Description (ligne vide pour terminer)")
        lignes = []
        while True:
            ligne = input("  > ")
            if ligne == "" and lignes:
                break
            elif ligne:
                lignes.append(ligne)
        description = "\n".join(lignes)

        try:
            resultat = analyser_ticket(titre=titre, description=description, client=client)
            print(f"\n{'═'*60}")
            print(resultat["procedure"])
            chemin = sauvegarder_procedure(resultat)
            print(f"\n  💾 Sauvegardé : {chemin}")
        except Exception as e:
            print(f"\n  ❌ Erreur : {e}")


# ══════════════════════════════════════════════════════════════
# POINT D'ENTRÉE
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--build":
            build_vectorstore()
        elif sys.argv[1] == "--rebuild" and len(sys.argv) > 2:
            rebuild_client(sys.argv[2].upper())
        elif sys.argv[1] == "--rebuild-all":
            build_vectorstore()
    else:
        mode_interactif()
