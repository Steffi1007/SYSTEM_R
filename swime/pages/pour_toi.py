"""Page « Pour toi » : recommandations selon genre + humeur + recherche (texte ou voix)."""

import random

import streamlit as st
from streamlit_searchbox import st_searchbox

from swime import etat, vocal
from swime.moteur import MOTS_HUMEUR, normaliser, normaliser_serie
from swime.theme import HUMEURS, appliquer_theme, compris, logo, titre_section

e = st.session_state
moteur = etat.moteur()
e.setdefault("requete", "")

# Repérage local et transparent : aucune clé API ni texte envoyé à un service externe.
MOTS_RESSENTI = {
    "calme": ["calme", "detendu", "detendue", "apaise", "apaisee", "serein", "sereine",
              "tranquille", "repos", "besoin de repos", "fatigue", "fatiguee", "epuise",
              "epuisee", "stresse", "stressee", "anxieux", "anxieuse", "angoisse",
              "deborde", "debordee", "sous pression", "a bout", "vidé", "vide"],
    "triste": ["triste", "deprime", "deprimee", "abattu", "abattue", "decu", "decue",
               "peine", "chagrin", "coeur brise", "mal au coeur", "nostalgie", "nostalgique",
               "seul", "seule", "solitude", "cafard", "rupture", "pleurer", "morose"],
    "joyeux": ["heureux", "heureuse", "content", "contente", "joyeux", "joyeuse", "fier",
               "fiere", "reconnaissant", "reconnaissante", "enthousiaste", "bonne humeur",
               "optimiste", "soulagé", "soulagée", "ça va bien"],
    "energique": ["energique", "motive", "motivee", "determine", "determinee", "plein d energie",
                  "pleine d energie", "en forme", "impatient", "impatiente", "pret a bouger",
                  "prete a bouger", "dynamique"],
    "enerve": ["enerve", "enervee", "en colere", "colere", "rage", "furieux", "furieuse",
               "frustre", "frustree", "irrite", "irritee", "agace", "agacee", "exaspere",
               "exasperee", "tendu", "tendue"],
    "fete": ["envie de faire la fete", "envie de danser", "faire la fete", "soirée", "soiree",
             "party", "danser", "celebrer", "ambiance de fete"],
    "concentration": ["concentre", "concentree", "focus", "productif", "productive", "revision",
                      "revisions", "etudier", "travailler", "besoin de me concentrer"],
    "romantique": ["amoureux", "amoureuse", "romantique", "amour", "coeur amoureux", "date"],
}

# Verbes et expressions qui décrivent ce que la personne veut obtenir de la musique.
OBJECTIFS_MUSICAUX = {
    "calme": ["me detendre", "me relaxer", "me calmer", "decompresser", "souffler",
              "faire redescendre la pression", "me poser", "me vider la tete", "m endormir",
              "m apaiser", "dormir"],
    "energique": ["me booster", "me motiver", "me donner la peche", "me reveiller",
                  "me mettre en mouvement", "me donner de l energie", "me remettre en forme"],
    "joyeux": ["me remonter le moral", "retrouver le sourire", "me changer les idees",
               "me rendre heureux", "me rendre heureuse", "me faire du bien", "me redonner la joie"],
    "fete": ["faire la fete", "danser", "bouger", "mettre l ambiance", "faire la fiesta"],
    "concentration": ["me concentrer", "rester concentre", "rester concentree", "reviser",
                      "travailler efficacement", "rester focus"],
    "triste": ["accueillir ma tristesse", "rester dans ma melancolie", "pleurer un bon coup",
               "une musique triste", "des chansons tristes"],
    "enerve": ["me defouler", "evacuer ma colere", "sortir ma rage", "canaliser ma colere"],
    "romantique": ["creer une ambiance romantique", "une ambiance romantique", "penser a l amour"],
}

LIBELLES_OBJECTIF = {
    "calme": "des sons pour souffler et te détendre",
    "energique": "des sons pour te booster",
    "joyeux": "des sons feel-good pour te remonter le moral",
    "fete": "des sons pour danser et mettre l’ambiance",
    "concentration": "des sons pour t’aider à te concentrer",
    "triste": "une ambiance mélancolique",
    "enerve": "des sons énergiques pour te défouler",
    "romantique": "une ambiance romantique",
}

NEGATIONS = {"pas", "jamais", "plus", "aucun", "aucune", "ni", "sans"}
RENFORCEURS = {"tres", "vraiment", "tellement", "completement", "extremement"}
ATTENUATEURS = {"un", "peu", "legerement"}
CONTRASTES = {"mais", "pourtant", "cependant", "plutot", "parcontre"}


def _occurrences_mots(texte, lexique):
    """Retourne les expressions repérées, en privilégiant la phrase la plus précise."""
    texte_norm = f" {normaliser(texte)} "
    trouvees = []
    for humeur, mots in lexique.items():
        for mot in sorted(set(mots), key=len, reverse=True):
            terme = normaliser(mot)
            if not terme:
                continue
            needle = f" {terme} "
            debut = texte_norm.find(needle)
            while debut >= 0:
                avant = texte_norm[:debut].split()
                contexte = avant[-5:]
                # Une négation proche annule le signal (« je ne suis pas triste »).
                dernier_contraste = max((i for i, t in enumerate(contexte) if t in CONTRASTES), default=-1)
                negation = any(t in NEGATIONS for t in contexte[dernier_contraste + 1:])
                if not negation:
                    longueur = len(terme.split())
                    poids = 1.0 + min(0.5, 0.18 * (longueur - 1))
                    if contexte and contexte[-1] in RENFORCEURS:
                        poids *= 1.25
                    if len(contexte) >= 2 and contexte[-2] == "un" and contexte[-1] == "peu":
                        poids *= 0.7
                    if any(t in CONTRASTES for t in contexte):
                        poids *= 1.2
                    trouvees.append((debut, debut + len(needle), humeur, mot, poids))
                debut = texte_norm.find(needle, debut + 1)
    # Écarte les doublons inclus dans une expression plus longue (« triste » dans « très triste »).
    retenues = []
    for occ in sorted(trouvees, key=lambda x: (x[0], -(x[1] - x[0]), -x[4])):
        if any(occ[0] < r[1] and occ[1] > r[0] for r in retenues):
            continue
        retenues.append(occ)
    return retenues


def humeur_decrite(texte):
    """Estime l'émotion dominante à partir de plusieurs expressions du paragraphe."""
    occurrences = _occurrences_mots(texte, MOTS_RESSENTI)
    if not occurrences:
        return None, []
    scores = {}
    par_humeur = {}
    for _, _, humeur, mot, poids in occurrences:
        scores[humeur] = scores.get(humeur, 0.0) + poids
        par_humeur.setdefault(humeur, []).append(mot)
    meilleure = max(scores, key=lambda h: (scores[h], max(o[0] for o in occurrences if o[2] == h)))
    return meilleure, list(dict.fromkeys(par_humeur[meilleure]))


def humeur_voulue(texte):
    """Détecte une intention explicite pour choisir l'énergie recherchée, si elle existe."""
    texte_norm = f" {normaliser(texte)} "
    marqueurs = (" je veux ", " j aimerais ", " j ai besoin de ", " j'ai besoin de ",
                 " j ai envie de ", " j aimerais bien ", " il me faut ", " pour ")
    marqueurs_norm = [normaliser(m) for m in marqueurs]
    candidats = []
    for humeur, mots in OBJECTIFS_MUSICAUX.items():
        for mot in mots:
            terme = normaliser(mot)
            debut = texte_norm.find(f" {terme} ")
            if debut < 0:
                continue
            avant = texte_norm[:debut]
            contexte = avant.split()[-5:]
            dernier_contraste = max((i for i, t in enumerate(contexte) if t in CONTRASTES), default=-1)
            if any(t in NEGATIONS for t in contexte[dernier_contraste + 1:]):
                continue
            explicite = any(m and m in avant[-100:] for m in marqueurs_norm)
            # Un objectif musical explicite passe devant l'émotion actuelle.
            score = (2 if explicite else 1, len(terme), debut)
            candidats.append((score, humeur, mot))
    if not candidats:
        return None, None
    _, humeur, expression = max(candidats, key=lambda x: x[0])
    return humeur, LIBELLES_OBJECTIF[humeur]

def suggestions_musique(texte):
    """Suggère les titres et artistes dont le nom commence par le texte saisi."""
    terme = normaliser(texte)
    if len(terme) < 2:
        return []

    # Prépare les champs une seule fois : le composant rappelle cette fonction
    # à chaque saisie, donc on évite de normaliser tout le catalogue à répétition.
    if not hasattr(moteur, "_swime_prefix_suggestions"):
        artistes_norm = normaliser_serie(moteur.df["artists"], garder=";")
        moteur._swime_prefix_suggestions = [
            (titre, tuple(a for a in artistes.split(";") if a), index)
            for index, (titre, artistes) in enumerate(
                zip(moteur._titres_norm, artistes_norm.tolist()))
        ]

    correspondances = []
    for titre_norm, artistes_norm, index in moteur._swime_prefix_suggestions:
        if titre_norm.startswith(terme):
            correspondances.append((0, index))  # priorité aux titres
        elif any(artiste.startswith(terme) for artiste in artistes_norm):
            correspondances.append((1, index))  # puis aux artistes

    def ordre_suggestion(item):
        popularite = moteur.df["popularity"].iat[item[1]]
        popularite = float(popularite) if popularite == popularite else 0.0
        return item[0], -popularite, item[1]

    correspondances.sort(key=ordre_suggestion)

    options = []
    for _, index in correspondances[:8]:
        morceau = moteur.df.iloc[index]
        artistes = str(morceau["artists"]).replace(";", ", ")
        libelle = f"{morceau['track_name']} — {artistes}"
        # Le texte renvoyé à la recherche précise le titre et l'artiste choisis.
        options.append((libelle, f"{morceau['track_name']} {artistes}"))
    return options


logo()

<<<<<<< HEAD
with st.expander("Comment te sens-tu aujourd’hui ?", icon=":material/psychology:", expanded=bool(e.get("description_active"))):
    st.caption("Décris ta journée ou ton humeur. Swime repère les mots d’émotion et les genres cités.")
=======
with st.expander("💭 Comment tu te sens aujourd’hui ?", expanded=bool(e.get("description_active"))):
    st.caption("Raconte ta journée, ton humeur ou l’énergie que tu aimerais retrouver. Swime adapte les sons à ton ressenti et à ton envie.")
    st.caption("Par exemple : « Je suis épuisée après cette journée, j’aimerais quelque chose pour me détendre. »")
>>>>>>> 446653e312bddd82c31260548f73f044e91e2bab
    with st.form("form_description_ressenti", clear_on_submit=True):
        description = st.text_area(
            "Décris ce que tu ressens",
            placeholder="Je me sens… / J’ai besoin de… / J’aimerais écouter quelque chose pour…",
            height=120,
            label_visibility="collapsed",
        )
        envoyer_description = st.form_submit_button(
<<<<<<< HEAD
            "Me recommander des musiques", icon=":material/auto_awesome:", type="primary", width="stretch")
=======
            "✨ Trouver ma bande-son", type="primary", width="stretch")
>>>>>>> 446653e312bddd82c31260548f73f044e91e2bab

    if envoyer_description:
        description = description.strip()
        if len(description) < 3:
            st.warning("Raconte-moi en quelques mots comment tu te sens ou ce que tu aimerais écouter.")
        else:
            humeur_ressentie, mots_detectes = humeur_decrite(description)
            humeur_objectif, objectif_libelle = humeur_voulue(description)
            analyse_description = moteur.analyser_requete(description)
            e.description_active = description
            # Une envie explicitement formulée (« me calmer », « me booster »)
            # devient la cible musicale ; sinon on suit l'émotion ressentie.
            e.humeur_description = humeur_objectif or humeur_ressentie or analyse_description.humeur
            e.humeur_ressentie_description = humeur_ressentie
            e.objectif_musical_description = objectif_libelle
            e.genres_description = analyse_description.genres
            e.mots_humeur_description = mots_detectes
            e.requete = ""
            e.requete_revision = e.get("requete_revision", 0) + 1
            e.graine = 0
            st.rerun()

    if e.get("description_active"):
        humeur_comprise = e.get("humeur_description")
        humeur_ressentie = e.get("humeur_ressentie_description")
        objectif = e.get("objectif_musical_description")
        genres_compris = e.get("genres_description", [])
        if objectif and humeur_ressentie:
            st.success(f"Ton ressenti est pris en compte ; je te propose {objectif}.")
        elif objectif:
            st.success(f"J’ai compris : tu cherches {objectif}.")
        elif humeur_comprise:
            mots = e.get("mots_humeur_description", [])
            detail = f" Repères : {', '.join(mots[:3])}." if mots else ""
            st.success(f"J’ai compris : {HUMEURS[humeur_comprise]['label']}.{detail}")
        elif genres_compris:
            st.success(f"J’ai repéré le genre : {', '.join(genres_compris)}.")
        else:
            st.info("Je n’ai pas repéré d’émotion ou d’envie musicale précise. Je garde tes préférences habituelles.")
        if st.button("Effacer cette description", key="effacer_description_ressenti"):
            for cle in ("description_active", "humeur_description", "humeur_ressentie_description",
                        "objectif_musical_description", "genres_description", "mots_humeur_description"):
                e[cle] = "" if cle == "description_active" else None if cle in (
                    "humeur_description", "humeur_ressentie_description", "objectif_musical_description") else []
            st.rerun()
col_recherche, col_vocal = st.columns([6, 1])

with col_vocal:
    with st.popover("Vocal", icon=":material/mic:", width="stretch"):
        if vocal.whisper_disponible():
            audio = st.audio_input("Dis ce que tu veux écouter")
            if audio is not None and e.get("dernier_audio") != audio.file_id:
                e.dernier_audio = audio.file_id
                with st.spinner("Je t'écoute..."):
                    e.requete = vocal.transcrire(audio)
                e.requete_revision = e.get("requete_revision", 0) + 1
                st.rerun()
        else:
            st.caption("Installe la reconnaissance vocale :\n\n`py -m pip install faster-whisper`")

with col_recherche:
    revision = e.get("requete_revision", 0)
    valeur = st_searchbox(
        suggestions_musique,
        key=f"recherche_musique_{revision}",
        label="Recherche",
        placeholder="Tape un titre ou un artiste…",
        default=e.get("requete") or None,
        default_searchterm=e.get("requete", ""),
        default_use_searchterm=True,
        edit_after_submit="option",
        debounce=250,
        help="Les suggestions du catalogue apparaissent pendant la saisie.",
    )
    requete = str(valeur or "")
    e.requete = requete

humeur_cible = e.get("humeur_description") or e.humeur
genres_cibles = list(dict.fromkeys(list(e.genres) + e.get("genres_description", [])))
resultats, req = moteur.recommander(
    genres=genres_cibles, humeur=humeur_cible, requete=requete, n=12, decouverte=e.decouverte,
    max_par_artiste=etat.max_par_artiste(),
    aleatoire=0.015 if e.graine else 0.0, seed=e.graine)

humeur = req.humeur or humeur_cible      # la recherche peut préciser l'humeur
appliquer_theme(humeur)

with col_recherche:
    elements = []
    if req.genres:
        elements.append(":material/music_note: " + ", ".join(req.genres))
    if req.humeur:
        elements.append(HUMEURS[req.humeur]["label"])
    if req.artiste:
        elements.append(":material/person: " + req.artiste)
    if req.decennie:
        elements.append(":material/history: Avant 1980" if req.decennie == -1 else f":material/calendar_month: Années {req.decennie}")
    if req.texte_libre:
        elements.append(f":material/search: « {req.texte_libre} »")
    if e.get("humeur_description") and not req.humeur:
        elements.append(HUMEURS[e.humeur_description]["label"])
    if e.get("genres_description"):
        elements.append(":material/queue_music: " + ", ".join(e.genres_description))
    compris(elements)

c_titre, c_melange = st.columns([5, 1])
with c_titre:
    libelle = ("Selon ton ressenti," if e.get("description_active") else
               "Pour ta recherche," if requete else "Pour toi, humeur")
    titre_section(libelle, HUMEURS[humeur]["label"])
with c_melange:
    if st.button("Mélanger", icon=":material/shuffle:", width="stretch"):
        e.graine = random.randint(1, 10**6)
        st.rerun()

if resultats.empty:
    st.info("Aucun morceau trouvé. Essaie un autre genre ou une autre recherche.")
etat.grille(resultats, humeur=humeur, prefixe="pt")



