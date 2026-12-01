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

MOTS_RESSENTI = {h: list(mots) for h, mots in MOTS_HUMEUR.items()}
MOTS_RESSENTI["calme"] += [
    "fatigue", "fatiguee", "fatigue", "epuise", "epuisee", "deborde", "debordee",
    "stress", "stresse", "stressee", "anxieux", "anxieuse", "angoisse", "angoisse",
    "besoin de repos", "besoin de calme", "serein", "sereine", "apaise", "apaisee",
]
MOTS_RESSENTI["triste"] += [
    "deprime", "deprimee", "abattu", "abattue", "decu", "decue", "peine", "chagrin",
    "coeur brise", "mal au coeur", "nostalgie", "j ai perdu", "manque quelqu un",
]
MOTS_RESSENTI["joyeux"] += [
    "fier", "fiere", "reconnaissant", "reconnaissante", "soulagé", "soulagée",
    "enthousiaste", "de bonne humeur", "ça va bien",
]
MOTS_RESSENTI["energique"] += [
    "motive", "motivee", "determine", "determinee", "plein d energie", "pleine d energie",
    "pret a bouger", "prete a bouger",
]
MOTS_RESSENTI["enerve"] += [
    "frustre", "frustree", "irrite", "irritee", "agace", "agacee", "exaspere", "exasperee",
]


def humeur_decrite(texte):
    """Repère l'humeur dominante à partir des mots du paragraphe, sans service externe."""
    texte_norm = f" {normaliser(texte)} "
    scores = {h: 0 for h in MOTS_RESSENTI}
    reconnus = {h: [] for h in MOTS_RESSENTI}
    negations = {"pas", "plus", "jamais", "aucun", "aucune", "ni", "sans"}

    for humeur, mots in MOTS_RESSENTI.items():
        for mot in set(mots):
            terme = normaliser(mot)
            if not terme:
                continue
            needle = f" {terme} "
            debut = texte_norm.find(needle)
            if debut < 0:
                continue
            avant = texte_norm[:debut].split()
            if negations.intersection(avant[-2:]):
                continue
            scores[humeur] += 1
            reconnus[humeur].append(mot)

    meilleure = max(scores, key=scores.get)
    if scores[meilleure] == 0:
        return None, []
    return meilleure, reconnus[meilleure]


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

with st.expander("Comment te sens-tu aujourd’hui ?", icon=":material/psychology:", expanded=bool(e.get("description_active"))):
    st.caption("Décris ta journée ou ton humeur. Swime repère les mots d’émotion et les genres cités.")
    with st.form("form_description_ressenti", clear_on_submit=True):
        description = st.text_area(
            "Décris ce que tu ressens",
            placeholder="Ex. Je suis fatiguée après une grosse journée et j'aimerais une musique douce pour me détendre.",
            height=110,
            label_visibility="collapsed",
        )
        envoyer_description = st.form_submit_button(
            "Me recommander des musiques", icon=":material/auto_awesome:", type="primary", width="stretch")

    if envoyer_description:
        description = description.strip()
        if not description:
            st.warning("Écris quelques mots sur ce que tu ressens.")
        else:
            humeur_detectee, mots_detectes = humeur_decrite(description)
            analyse_description = moteur.analyser_requete(description)
            e.description_active = description
            e.humeur_description = humeur_detectee or analyse_description.humeur
            e.genres_description = analyse_description.genres
            e.mots_humeur_description = mots_detectes
            # La recherche de morceau ne doit pas interférer avec le nouveau profil.
            e.requete = ""
            e.requete_revision = e.get("requete_revision", 0) + 1
            e.graine = 0
            st.rerun()

    if e.get("description_active"):
        humeur_comprise = e.get("humeur_description")
        genres_compris = e.get("genres_description", [])
        if humeur_comprise:
            mots = e.get("mots_humeur_description", [])
            detail = f" Repères : {', '.join(mots[:4])}." if mots else ""
            st.success(f"J'ai compris : {HUMEURS[humeur_comprise]['label']}.{detail}")
        elif genres_compris:
            st.success(f"J'ai repéré le genre : {', '.join(genres_compris)}.")
        else:
            st.info("Je n'ai pas repéré d'émotion ou de genre précis. Je garde ton humeur habituelle.")
        if st.button("Effacer cette description", key="effacer_description_ressenti"):
            e.description_active = ""
            e.humeur_description = None
            e.genres_description = []
            e.mots_humeur_description = []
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
