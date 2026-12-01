"""Page ouverte depuis un lien public : ?pl=<jeton>"""

import streamlit as st

from swime import donnees, etat
from swime.theme import logo, titre_section

trouve = donnees.playlist_publique(etat.db(), st.query_params.get("pl"))
if trouve is None:
    logo()
    st.warning("Ce lien de partage n'existe pas ou a été désactivé par son créateur.")
    st.stop()

nom, auteur, ids = trouve
logo(f"{auteur} a partagé une playlist avec toi")
titre_section(":material/share:", nom)

pl = etat.morceaux(ids)
st.caption(f"{len(pl)} morceaux · {round(pl['duration_ms'].sum() / 60000)} min · par {auteur}")

if etat.uid() is None:
    st.info("Connecte-toi ou crée un compte (menu de gauche) pour l'ajouter à tes playlists.")
elif st.button("Ajouter à mes playlists", icon=":material/playlist_add:", type="primary"):
    st.session_state.playlist_active = donnees.creer_playlist(etat.db(), etat.uid(),
                                                              f"{nom} (de {auteur})", ids)
    st.toast(f"« {nom} » ajoutée à tes playlists", icon=":material/queue_music:")

etat.grille(pl, prefixe="sh")
