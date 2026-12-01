"""Page « Mes playlists » : créer, générer, compléter et partager des playlists."""

import io
import re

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
    choix = st.selectbox("Playlist active (les + ajoutent ici)", [p["id"] for p in mes],
                         index=[p["id"] for p in mes].index(pid),
                         format_func=lambda i: next(p["nom"] for p in mes if p["id"] == i))
    if choix != pid:
        e.playlist_active = choix
        st.rerun()
with c2:
    with st.popover("Nouvelle playlist", icon=":material/add:", width="stretch"):
        nouveau = st.text_input("Nom", placeholder="Road trip d'été")
        if st.button("Créer", type="primary"):
            try:
                e.playlist_active = donnees.creer_playlist(con, uid, nouveau)
                st.rerun()
            except donnees.ErreurSwime as err:
                st.error(str(err))

# -- Générateur -----------------------------------------------------------------
with st.expander("Générer une playlist automatiquement", icon=":material/auto_awesome:"):
    g1, g2 = st.columns(2)
    nom_gen = g1.text_input("Nom de la playlist", value="Mon mix Swime")
    humeur_gen = g2.selectbox("Humeur", list(HUMEURS), index=list(HUMEURS).index(e.humeur),
                              format_func=lambda h: HUMEURS[h]["nom"])
    consigne = st.text_input("Consigne (optionnel)",
                             placeholder="rap français, style Daft Punk, pour courir...")
    minutes = st.slider("Durée", 10, 120, 30, 5, format="%d min")
    if st.button("Générer", type="primary"):
        res, _ = moteur.recommander(genres=e.genres, humeur=humeur_gen, requete=consigne,
                                    n=200, decouverte=e.decouverte,
                                    max_par_artiste=etat.max_par_artiste())
        total, choisis = 0, []
        for _, m in res.iterrows():
            if total >= minutes * 60_000:
                break
            choisis.append(m["track_id"])
            total += m["duration_ms"]
        e.playlist_active = donnees.creer_playlist(con, uid, nom_gen or "Mon mix Swime", choisis)
        st.toast(f"{len(choisis)} morceaux, {round(total / 60000)} min", icon=":material/auto_awesome:")
        st.rerun()

# -- Import d'une playlist Spotify ------------------------------------------------
with st.expander("Importer une playlist Spotify", icon=":material/upload_file:"):
    st.markdown(
        "1. Va sur **exportify.net**, connecte-toi avec Spotify et clique sur **Export** à côté "
        "de ta playlist : tu obtiens un fichier CSV.\n"
        "2. Dépose ce fichier ici. Swime retrouve les morceaux qui sont dans son catalogue.")
    fichier = st.file_uploader("Fichier CSV de la playlist", type=["csv"])
    if fichier is not None:
        import pandas as pd
        imp = pd.read_csv(fichier)
        colonne = lambda *noms: next((c for c in imp.columns if c.lower() in noms), None)
        c_id = colonne("track uri", "track id", "uri", "spotify_id", "track_id", "id")
        c_titre = colonne("track name", "track_name", "name", "titre", "title")
        c_art = colonne("artist name(s)", "artists", "artist", "artiste", "artistes")
        if not (c_id or (c_titre and c_art)):
            st.error("Je ne reconnais pas ce fichier : il faut une colonne d'identifiant Spotify, "
                     "ou des colonnes titre et artiste.")
        else:
            lignes = [{"id": r.get(c_id) if c_id else None, "titre": r.get(c_titre, ""),
                       "artistes": r.get(c_art, "")} for r in imp.to_dict("records")]
            trouves, manquants = moteur.retrouver(lignes)
            st.markdown(f"**{len(trouves)} morceaux sur {len(lignes)}** sont dans le catalogue "
                        f"de Swime.")
            if manquants:
                with st.popover(f"Voir les {len(manquants)} introuvables"):
                    for l in manquants:
                        st.markdown(f"- {l['titre']} · {l['artistes']}")
            nom_imp = st.text_input("Nom de la playlist importée",
                                    value=fichier.name.rsplit(".", 1)[0][:60])
            if trouves and st.button("Importer", type="primary"):
                e.playlist_active = donnees.creer_playlist(con, uid, nom_imp, trouves)
                st.toast(f"{len(trouves)} morceaux importés", icon=":material/upload_file:")
                st.rerun()

# -- Contenu de la playlist active ----------------------------------------------
ids = donnees.morceaux_playlist(con, uid, pid)
pl = etat.morceaux(ids)

t1, t2 = st.columns([4, 1])
with t1:
    titre_section(":material/queue_music:", nom)
with t2:
    with st.popover("Gérer", icon=":material/settings:", width="stretch"):
        nv = st.text_input("Renommer", value=nom)
        if st.button("Renommer") and afficher_erreur(donnees.renommer_playlist, con, uid, pid, nv):
            st.rerun()
        st.divider()
        if len(mes) > 1 and st.button("Supprimer cette playlist", icon=":material/delete:"):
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
    st.info("Ta playlist est vide. Ajoute des morceaux avec le bouton + sur la page « Pour toi », "
            "ou génère-en une automatiquement.")
else:
    # Spotify ne fournit pas les fichiers audio à Swime. Son lecteur intégré
    # permet d'écouter les titres avec les règles du compte Spotify de chacun.
    ids_valides = {str(tid) for tid in pl["track_id"].dropna()}
    tid_lecture = str(e.get("morceau_en_lecture", ""))
    if tid_lecture not in ids_valides:
        tid_lecture = str(pl.iloc[0]["track_id"])
        e.morceau_en_lecture = tid_lecture
    morceau_lecture = pl.loc[pl["track_id"].astype(str) == tid_lecture].iloc[0]
    titre_section(":material/play_circle:", "Écouter ta playlist")
    st.markdown(f"**{morceau_lecture['track_name']}** · "
                f"{str(morceau_lecture['artists']).replace(';', ', ')}")
    # Les identifiants du catalogue sont normalement des IDs Spotify nus.
    # On tolère aussi les URI/liens pour les éventuels imports qui en contiennent.
    match_spotify = re.search(r"(?:track/|spotify:track:)([A-Za-z0-9]+)", tid_lecture)
    spotify_id = match_spotify.group(1) if match_spotify else tid_lecture
    if re.fullmatch(r"[A-Za-z0-9]{22}", spotify_id):
        url_spotify = f"https://open.spotify.com/track/{spotify_id}"
        st.iframe(f"https://open.spotify.com/embed/track/{spotify_id}?theme=0",
                  height=152, alt=f"Lecteur Spotify : {morceau_lecture['track_name']}")
        st.link_button("Ouvrir et écouter sur Spotify", url_spotify,
                       help="Ouvre le morceau dans Spotify si le lecteur intégré ne démarre pas.")
        st.caption("La lecture intégrée est fournie par Spotify. Si elle est bloquée dans le navigateur, "
                   "ouvre le morceau dans Spotify et connecte-toi à ton compte.")
    else:
        st.info("Ce morceau n'a pas d'identifiant Spotify exploitable pour le lecteur.")

    for i, m in pl.iterrows():
        a, b, c, d = st.columns([5, 2.5, 1.5, 1])
        a.markdown(f"**{i + 1}. {m['track_name']}**  \n{m['artists'].replace(';', ', ')}")
        id_morceau = str(m["track_id"])
        match_id = re.search(r"(?:track/|spotify:track:)([A-Za-z0-9]+)", id_morceau)
        spotify_id = match_id.group(1) if match_id else id_morceau
        if re.fullmatch(r"[A-Za-z0-9]{22}", spotify_id):
            a.link_button("Écouter sur Spotify", f"https://open.spotify.com/track/{spotify_id}",
                          icon=":material/open_in_new:",
                          help="Ouvre le lecteur Spotify pour lancer ce morceau.")
        else:
            a.caption("Lecture Spotify indisponible pour ce morceau.")
        b.caption(f"{m['genre']} · {int(m['duration_ms'] // 60000)}:"
                  f"{int(m['duration_ms'] % 60000 // 1000):02d}")
        if c.button("Clip", icon=":material/movie:", key=f"clip{pid}{m['track_id']}", help="Aperçu du clip"):
            etat.ouvrir_apercu_clip(m["track_id"], m["track_name"], m["artists"])
        if d.button("", icon=":material/delete:", key=f"del{m['track_id']}", help="Retirer"):
            donnees.retirer_morceau(con, uid, pid, m["track_id"])
            st.rerun()

    # -- Partage --------------------------------------------------------------
    titre_section("Partager", "ta playlist")
    st.caption(":material/lock: Ta playlist est privée : personne ne la voit tant que tu ne la partages pas.")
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
            d1.markdown(f":material/person: {dest}")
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
            if "localhost" in lien or "127.0.0.1" in lien:
                st.caption(":material/warning: Ce lien ne marche que sur cet ordinateur.")
            elif re.match(r"https?://\d+\.\d+\.\d+\.\d+", lien):
                st.caption(":material/wifi: Ce lien et ce QR code marchent sur les téléphones et PC connectés "
                           "au même Wi-Fi que cet ordinateur, tant que Swime est lancé.")

    export = pl[["track_name", "artists", "genre"]].assign(
        lien_spotify="https://open.spotify.com/track/" + pl["track_id"])
    st.download_button("Exporter en CSV", export.to_csv(index=False), f"{nom}.csv", "text/csv",
                       icon=":material/download:")

    # -- Compléter --------------------------------------------------------------
    titre_section("Pour compléter", "ta playlist")
    etat.grille(moteur.similaires_a(ids, n=6), prefixe="pl", lecteur=False)

# -- Partagées avec moi -----------------------------------------------------------
recues = donnees.partagees_avec_moi(con, uid)
if recues:
    titre_section("Partagées", "avec moi")
    for r in recues:
        with st.expander(f"{r['nom']} — de {r['de']}", icon=":material/inbox:"):
            recus_ids = donnees.morceaux_playlist(con, uid, r["id"])
            for _, m in etat.morceaux(recus_ids).iterrows():
                st.markdown(f"- **{m['track_name']}** · {m['artists'].replace(';', ', ')}")
            if st.button("Copier dans mes playlists", icon=":material/playlist_add:", key=f"copie{r['id']}"):
                e.playlist_active = donnees.creer_playlist(con, uid, f"{r['nom']} (de {r['de']})",
                                                           recus_ids)
                st.rerun()
