"""Page « Pour toi » : recommandations selon genre + humeur + recherche (texte ou voix)."""

import random

import streamlit as st

from swime import etat, vocal
from swime.theme import HUMEURS, appliquer_theme, compris, logo, titre_section

e = st.session_state
moteur = etat.moteur()
e.setdefault("requete", "")

logo()
col_recherche, col_vocal = st.columns([6, 1])

with col_vocal:
    with st.popover("🎤 Vocal", width="stretch"):
        if vocal.whisper_disponible():
            audio = st.audio_input("Dis ce que tu veux écouter")
            if audio is not None and e.get("dernier_audio") != audio.file_id:
                e.dernier_audio = audio.file_id
                with st.spinner("Je t'écoute..."):
                    e.requete = vocal.transcrire(audio)
                st.rerun()
        else:
            st.caption("Installe la reconnaissance vocale :\n\n`py -m pip install faster-whisper`")

with col_recherche:
    requete = st.text_input("Recherche", key="requete",
                            placeholder="rap pour le sport, daft punk, rock des années 80, musique pour réviser...",
                            label_visibility="collapsed")

resultats, req = moteur.recommander(
    genres=e.genres, humeur=e.humeur, requete=requete, n=12, decouverte=e.decouverte,
    max_par_artiste=etat.max_par_artiste(),
    aleatoire=0.015 if e.graine else 0.0, seed=e.graine)

humeur = req.humeur or e.humeur          # la recherche peut changer l'humeur
appliquer_theme(humeur)

with col_recherche:
    elements = []
    if req.genres:
        elements.append("🎸 " + ", ".join(req.genres))
    if req.humeur:
        elements.append(HUMEURS[req.humeur]["label"])
    if req.artiste:
        elements.append("🎤 " + req.artiste)
    if req.decennie:
        elements.append("📻 Avant 1980" if req.decennie == -1 else f"📻 Années {req.decennie}")
    if req.texte_libre:
        elements.append(f"🔍 « {req.texte_libre} »")
    compris(elements)

c_titre, c_melange = st.columns([5, 1])
with c_titre:
    titre_section("Pour ta recherche," if requete else "Pour toi, humeur", HUMEURS[humeur]["label"])
with c_melange:
    if st.button("🔀 Mélanger", width="stretch"):
        e.graine = random.randint(1, 10**6)
        st.rerun()

if resultats.empty:
    st.info("Aucun morceau trouvé. Essaie un autre genre ou une autre recherche.")
etat.grille(resultats, humeur=humeur, prefixe="pt")
