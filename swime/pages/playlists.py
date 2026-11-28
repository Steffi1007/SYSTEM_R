"""Page « Mes playlists » : créer, générer, compléter et partager des playlists."""

import io

import qrcode
import streamlit as st

from swime import donnees, etat
from swime.theme import HUMEURS, chiffre, titre_section

e = st.session_state
moteur = etat.moteur()
con, uid = etat.db(), etat.uid()


def afficher_erreur(fonction, *args):
    try:
        fonction(*args)
        return True
    except donnees.ErreurSwime as err:
        st.error(str(err))
        return False


titre_section("Mes", "playlists")

# -- Choisir / créer ------------------------------------------------------------
pid, nom = etat.playlist_active()
mes = etat.playlists()
c1, c2 = st.columns([2, 1])
with c1:
    choix = st.selectbox("Playlist active (les ➕ ajoutent ici)", [p["id"] for p in mes],
                         index=[p["id"] for p in mes].index(pid),
                         format_func=lambda i: next(p["nom"] for p in mes if p["id"] == i))
    if choix != pid:
        e.playlist_active = choix
        st.rerun()
with c2:
    with st.popover("➕ Nouvelle playlist", width="stretch"):
        nouveau = st.text_input("Nom", placeholder="Road trip d'été")
        if st.button("Créer", type="primary"):
            try:
                e.playlist_active = donnees.creer_playlist(con, uid, nouveau)
                st.rerun()
            except donnees.ErreurSwime as err:
                st.error(str(err))

# -- Générateur -----------------------------------------------------------------
with st.expander("✨ Générer une playlist automatiquement"):
    g1, g2 = st.columns(2)
    nom_gen = g1.text_input("Nom de la playlist", value="Mon mix Swime")
    humeur_gen = g2.selectbox("Humeur", list(HUMEURS), index=list(HUMEURS).index(e.humeur),
                              format_func=lambda h: HUMEURS[h]["label"])
    consigne = st.text_input("Consigne (optionnel)",
                             placeholder="rap français, style Daft Punk, pour courir...")
    minutes = st.slider("Durée", 10, 120, 30, 5, format="%d min")
    if st.button("Générer", type="primary"):
        res, _ = moteur.recommander(genres=e.genres, humeur=humeur_gen, requete=consigne,
                                    n=200, decouverte=e.decouverte, max_par_artiste=1)
        total, choisis = 0, []
        for _, m in res.iterrows():
            if total >= minutes * 60_000:
                break
            choisis.append(m["track_id"])
            total += m["duration_ms"]
        e.playlist_active = donnees.creer_playlist(con, uid, nom_gen or "Mon mix Swime", choisis)
        st.toast(f"{len(choisis)} morceaux, {round(total / 60000)} min", icon="✨")
        st.rerun()

# -- Contenu de la playlist active ----------------------------------------------
ids = donnees.morceaux_playlist(con, uid, pid)
pl = etat.morceaux(ids)

t1, t2 = st.columns([4, 1])
with t1:
    titre_section("🎶", nom)
with t2:
    with st.popover("⚙️ Gérer", width="stretch"):
        nv = st.text_input("Renommer", value=nom)
        if st.button("Renommer") and afficher_erreur(donnees.renommer_playlist, con, uid, pid, nv):
            st.rerun()
        st.divider()
        if len(mes) > 1 and st.button("🗑 Supprimer cette playlist"):
            donnees.supprimer_playlist(con, uid, pid)
            e.playlist_active = None
            st.rerun()

k1, k2, k3 = st.columns(3)
with k1:
    chiffre("Morceaux", len(pl))
with k2:
    chiffre("Durée", f"{round(pl['duration_ms'].sum() / 60000) if len(pl) else 0} min")
with k3:
    hum = moteur.humeur_dominante(ids)
    chiffre("Ambiance", HUMEURS[hum]["label"] if hum else "—")

if pl.empty:
    st.info("Ta playlist est vide. Ajoute des morceaux avec ➕ sur la page « Pour toi », "
            "ou génère-en une automatiquement.")
else:
    for i, m in pl.iterrows():
        a, b, c = st.columns([6, 3, 1])
        a.markdown(f"**{i + 1}. {m['track_name']}**  \n{m['artists'].replace(';', ', ')}")
        b.caption(f"{m['genre']} · {int(m['duration_ms'] // 60000)}:"
                  f"{int(m['duration_ms'] % 60000 // 1000):02d}")
        if c.button("🗑", key=f"del{m['track_id']}", help="Retirer"):
            donnees.retirer_morceau(con, uid, pid, m["track_id"])
            st.rerun()

    # -- Partage --------------------------------------------------------------
    titre_section("Partager", "ta playlist")
    st.caption("🔒 Ta playlist est privée : personne ne la voit tant que tu ne la partages pas.")
    p1, p2 = st.columns(2)

    with p1:
        st.markdown("**À un ami sur Swime**")
        with st.form("partage_ami", clear_on_submit=True):
            ami = st.text_input("Pseudo de ton ami", placeholder="tom_92")
            if st.form_submit_button("Partager") and ami:
                if afficher_erreur(donnees.partager_avec, con, uid, pid, ami):
                    st.success(f"Partagée avec {ami}. Elle apparaît dans ses playlists.")
        for dest in donnees.destinataires(con, uid, pid):
            d1, d2 = st.columns([3, 1])
            d1.markdown(f"👤 {dest}")
            if d2.button("Retirer", key=f"unshare{dest}"):
                donnees.retirer_partage(con, uid, pid, dest)
                st.rerun()

    with p2:
        st.markdown("**Par lien et QR code** (même sans compte)")
        jeton = next(p["jeton_public"] for p in etat.playlists() if p["id"] == pid)
        actif = st.toggle("Lien public activé", value=bool(jeton))
        if actif and not jeton:
            donnees.activer_lien_public(con, uid, pid)
            st.rerun()
        if not actif and jeton:
            donnees.desactiver_lien_public(con, uid, pid)
            st.rerun()
        if jeton:
            lien = etat.lien_public(jeton)
            st.code(lien, language=None)
            image = qrcode.make(lien, border=2)
            tampon = io.BytesIO()
            image.save(tampon, format="PNG")
            st.image(tampon.getvalue(), width=200)
            if "localhost" in lien:
                st.caption("⚠️ Ce lien ne marche que sur cet ordinateur tant que l'appli n'est "
                           "pas en ligne.")

    export = pl[["track_name", "artists", "genre"]].assign(
        lien_spotify="https://open.spotify.com/track/" + pl["track_id"])
    st.download_button("⬇️ Exporter en CSV", export.to_csv(index=False), f"{nom}.csv", "text/csv")

    # -- Compléter --------------------------------------------------------------
    titre_section("Pour compléter", "ta playlist")
    etat.grille(moteur.similaires_a(ids, n=6), prefixe="pl", lecteur=False)

# -- Partagées avec moi -----------------------------------------------------------
recues = donnees.partagees_avec_moi(con, uid)
if recues:
    titre_section("Partagées", "avec moi")
    for r in recues:
        with st.expander(f"📩 {r['nom']} — de {r['de']}"):
            recus_ids = donnees.morceaux_playlist(con, uid, r["id"])
            for _, m in etat.morceaux(recus_ids).iterrows():
                st.markdown(f"- **{m['track_name']}** · {m['artists'].replace(';', ', ')}")
            if st.button("➕ Copier dans mes playlists", key=f"copie{r['id']}"):
                e.playlist_active = donnees.creer_playlist(con, uid, f"{r['nom']} (de {r['de']})",
                                                           recus_ids)
                st.rerun()
