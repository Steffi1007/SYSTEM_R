"""Page « Mon compte » : mot de passe, export des données, suppression du compte."""

import json

import streamlit as st

from swime import donnees, etat
from swime.theme import titre_section

e = st.session_state
con, uid = etat.db(), etat.uid()

titre_section("Mon", "compte")
st.markdown(f"Connecté en tant que **{e.pseudo}**. Tes playlists, tes « j'aime » et ton profil "
            "sont enregistrés et privés. Une playlist n'est visible par d'autres que si tu la "
            "partages.")

with st.expander("Changer mon mot de passe", icon=":material/key:"):
    with st.form("mdp", clear_on_submit=True):
        ancien = st.text_input("Mot de passe actuel", type="password")
        nouveau = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        if st.form_submit_button("Changer"):
            try:
                donnees.changer_mot_de_passe(con, uid, ancien, nouveau)
                st.success("Mot de passe changé.")
            except donnees.ErreurSwime as err:
                st.error(str(err))

with st.expander("Télécharger mes données", icon=":material/inventory_2:"):
    st.caption("Tout ce que Swime sait de toi, dans un fichier (sans ton mot de passe).")
    st.download_button("Télécharger (JSON)",
                       json.dumps(donnees.exporter_donnees(con, uid), ensure_ascii=False,
                                  indent=2),
                       f"swime_{e.pseudo}.json", "application/json")

with st.expander("Supprimer mon compte", icon=":material/delete_forever:"):
    st.warning("Ton compte, tes playlists, tes « j'aime » et tes partages seront effacés "
               "définitivement. Ce n'est pas réversible.")
    with st.form("suppression"):
        mdp = st.text_input("Confirme avec ton mot de passe", type="password")
        if st.form_submit_button("Supprimer définitivement"):
            try:
                donnees.supprimer_compte(con, uid, mdp)
                etat.deconnecter()
                st.rerun()
            except donnees.ErreurSwime as err:
                st.error(str(err))
