"""Page de connexion / création de compte."""

import streamlit as st

from swime import donnees, etat
from swime.theme import logo

gauche, centre, droite = st.columns([1, 2, 1])
with centre:
    logo("La musique qui suit ton humeur")
    st.markdown("Connecte-toi pour retrouver ton profil, tes playlists et tes coups de cœur. "
                "Tes données restent **privées** : personne d'autre ne peut les voir.")

    onglet_connexion, onglet_inscription = st.tabs(["Se connecter", "Créer un compte"])

    with onglet_connexion:
        with st.form("connexion"):
            pseudo = st.text_input("Pseudo")
            mdp = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter", type="primary", width="stretch"):
                try:
                    etat.connecter(donnees.verifier_connexion(etat.db(), pseudo, mdp))
                    st.rerun()
                except donnees.ErreurSwime as err:
                    st.error(str(err))

    with onglet_inscription:
        with st.form("inscription"):
            pseudo_n = st.text_input("Choisis un pseudo", help="3 à 20 caractères : lettres, "
                                     "chiffres, _ . -  · C'est ce que tes amis taperont pour "
                                     "te partager une playlist.")
            mdp_n = st.text_input("Mot de passe (8 caractères minimum)", type="password")
            mdp_n2 = st.text_input("Confirme le mot de passe", type="password")
            if st.form_submit_button("Créer mon compte", type="primary", width="stretch"):
                if mdp_n != mdp_n2:
                    st.error("Les deux mots de passe ne sont pas identiques.")
                else:
                    try:
                        etat.connecter(donnees.creer_compte(etat.db(), pseudo_n, mdp_n))
                        st.rerun()
                    except donnees.ErreurSwime as err:
                        st.error(str(err))
