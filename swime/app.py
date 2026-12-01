"""
Swime — la musique qui suit ton humeur.

Lancer :  py -m streamlit run app.py      (Windows)
          python -m streamlit run app.py  (Mac / Linux)
Le dataset doit être dans data/

Ce fichier gère la navigation en haut de page (selon que l'utilisateur est
connecté ou non) et le menu Profil commun. Chaque page est un fichier de pages/.
"""

import streamlit as st

from swime import etat
from swime.theme import HUMEURS, appliquer_theme, icone

st.set_page_config(page_title="Swime", page_icon=":material/graphic_eq:", layout="wide")
e = st.session_state
connecte = etat.uid() is not None

# -- Pages --------------------------------------------------------------------
lien_partage = "pl" in st.query_params
page_partage = st.Page("pages/partage.py", title="Playlist partagée", icon=":material/share:",
                       default=lien_partage)

if connecte:
    pages = [
        st.Page("pages/pour_toi.py", title="Pour toi", icon=":material/headphones:", default=not lien_partage),
        st.Page("pages/explorer.py", title="Explorer les genres", icon=":material/explore:"),
        st.Page("pages/playlists.py", title="Mes playlists", icon=":material/queue_music:"),
        st.Page("pages/wrapped.py", title="Mon Wrapped", icon=":material/insights:"),
        st.Page("pages/evaluation.py", title="Évaluation", icon=":material/analytics:"),
        st.Page("pages/compte.py", title="Mon compte", icon=":material/account_circle:"),
    ]
else:
    pages = [st.Page("pages/connexion.py", title="Connexion", icon=":material/login:",
                     default=not lien_partage)]
if lien_partage:
    pages.insert(0, page_partage)
navigation = st.navigation(pages, position="top")

moteur = etat.moteur()
e.setdefault("humeur", "fete")
e.setdefault("graine", 0)
e.setdefault("max_artiste", "Illimité")

appliquer_theme(e.humeur)

# -- En-tête commun : marque à gauche, profil à droite --------------------------
marque, espace, profil = st.columns([1.5, 6, 2.5], vertical_alignment="center")
with marque:
    st.markdown('<p style="font-family:\'Space Grotesk\',sans-serif;font-size:1.7rem;'
                'font-weight:700;color:var(--sw-accent);margin:0">' + icone("graphic_eq") + ' Swime</p>',
                unsafe_allow_html=True)
if connecte:
    with profil:
        with st.popover(f"{e.pseudo} · Profil", icon=":material/account_circle:", width="stretch"):
            if st.button("Se déconnecter", icon=":material/logout:", width="stretch"):
                etat.deconnecter()
                st.rerun()
            st.markdown("### Tes préférences")
            st.multiselect("Tes genres", moteur.genres, key="genres")
            choix = st.pills("Ton humeur", list(HUMEURS), default=e.humeur,
                             format_func=lambda h: HUMEURS[h]["label"])
            if choix:
                e.humeur = choix
            st.slider("Découverte", 0.0, 1.0, step=0.1, key="decouverte",
                      help="0 = uniquement tes genres · 1 = ouvert aux genres proches")
            st.select_slider("Sons max par artiste", options=[1, 2, 3, 5, 10, "Illimité"],
                             key="max_artiste",
                             help="Pour varier les artistes, ou afficher tous les sons d'un artiste.")
            etat.sauvegarder_profil()
            _, nom_pl = etat.playlist_active()
            st.caption(f":material/queue_music: Playlist active : **{nom_pl}** · :material/favorite: {len(etat.aimes())} aimés")

# Barre « En cours d'écoute » : placée avant la page pour rester identique d'une page
# à l'autre (la musique continue quand on change de page)
etat.barre_ecoute()

navigation.run()
