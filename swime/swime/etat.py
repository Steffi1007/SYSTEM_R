"""
État partagé entre les pages de Swime : moteur, profil, playlists, morceaux aimés,
et l'affichage des cartes de morceaux (utilisé par plusieurs pages).
"""

import hashlib
import pickle
import re
from pathlib import Path
from urllib.parse import quote

import requests
import streamlit as st

from swime import donnees
from swime.moteur import MoteurSwime
from swime.sources import construire_catalogue, lister_fichiers
from swime.theme import HUMEURS, carte_morceau, icone

DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"


def fichiers_donnees():
    """Tous les CSV de data/ et data/sources/."""
    return sorted(DOSSIER_DATA.glob("*.csv")) + sorted(DOSSIER_DATA.glob("sources/*.csv"))


def _empreinte(fichiers):
    """Change si un fichier de données ou le code de préparation change -> cache refait."""
    dossier_code = Path(__file__).parent
    contenu = b"".join((dossier_code / f).read_bytes() for f in ("moteur.py", "sources.py"))
    infos = "|".join(f"{f.name}-{f.stat().st_size}-{f.stat().st_mtime_ns}" for f in fichiers)
    return hashlib.md5(contenu + infos.encode()).hexdigest()[:12]


@st.cache_resource(show_spinner="Swime prépare le catalogue... (le tout premier lancement "
                                "prend 1 à 3 minutes, les suivants quelques secondes)")
def _charger(empreinte):
    cache = DOSSIER_DATA / f".cache_swime_{empreinte}.pkl"
    if cache.exists():
        try:
            with open(cache, "rb") as f:
                return pickle.load(f)
        except Exception:
            cache.unlink(missing_ok=True)       # cache abîmé : on le refait
    morceaux, extras, rapport = construire_catalogue(DOSSIER_DATA)
    m = MoteurSwime(morceaux, annees=extras["par_annee"], rapport=rapport)
    for ancien in DOSSIER_DATA.glob(".cache_swime_*.pkl"):
        ancien.unlink(missing_ok=True)
    try:
        with open(cache, "wb") as f:
            pickle.dump(m, f, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError:
        pass                                    # pas grave : on n'aura juste pas de cache
    return m


def moteur():
    fichiers = fichiers_donnees()
    if not lister_fichiers(DOSSIER_DATA).get("morceaux_genre") and \
            not lister_fichiers(DOSSIER_DATA).get("morceaux"):
        st.error(f"Aucun dataset de morceaux trouvé.\n\nPlace les fichiers CSV dans ce dossier "
                 f"(ou dans son sous-dossier sources), puis recharge la page :\n\n`{DOSSIER_DATA}`")
        st.stop()
    return _charger(_empreinte(fichiers))


# -- Base de données et utilisateur connecté --------------------------------------
@st.cache_resource(show_spinner="Connexion à la base MySQL...")
def _db():
    return donnees.connexion()


def db():
    try:
        return _db()
    except donnees.ErreurSwime as err:
        st.error(str(err), icon=":material/power_off:")
        st.stop()


def uid():
    return st.session_state.get("uid")


def connecter(identifiant):
    """Charge le profil de l'utilisateur dans la session."""
    e = st.session_state
    e.uid = identifiant
    e.pseudo = donnees.pseudo_de(db(), identifiant)
    profil = donnees.lire_profil(db(), identifiant)
    e.genres = profil.get("genres", ["pop", "hip-hop"])
    e.humeur = profil.get("humeur", "fete")
    e.decouverte = profil.get("decouverte", 0.3)
    e.max_artiste = profil.get("max_artiste", "Illimité")
    e.graine = 0
    # On rouvre la dernière playlist utilisée (et non toujours la première)
    ids_pl = [p["id"] for p in donnees.mes_playlists(db(), identifiant)]
    derniere = profil.get("playlist_active")
    e.playlist_active = derniere if derniere in ids_pl else (ids_pl[0] if ids_pl else None)
    # Le dernier son écouté revient dans la barre « En cours d'écoute »
    recents = donnees.ecoutes_recentes(db(), identifiant, 1)
    e.en_cours = recents[0] if recents else None
    e.reprise = bool(recents)          # « Reprendre l'écoute » tant qu'on n'a rien relancé


def deconnecter():
    for cle in list(st.session_state.keys()):
        del st.session_state[cle]


def sauvegarder_profil():
    e = st.session_state
    profil = {"genres": list(e.genres), "humeur": e.humeur, "decouverte": e.decouverte,
              "max_artiste": e.get("max_artiste", "Illimité"),
              "playlist_active": e.get("playlist_active")}
    if e.get("_profil_enregistre") != profil:
        donnees.enregistrer_profil(db(), uid(), profil)
        e._profil_enregistre = profil


def max_par_artiste():
    v = st.session_state.get("max_artiste", "Illimité")
    return None if v == "Illimité" else int(v)


def humeur_label(cle):
    return HUMEURS.get(cle, {"label": cle})["label"]


# -- Playlists ----------------------------------------------------------------
def playlists():
    return donnees.mes_playlists(db(), uid())


def playlist_active():
    """(id, nom) de la playlist active ; en crée une si besoin."""
    e = st.session_state
    pls = playlists()
    if not pls:
        donnees.creer_playlist(db(), uid(), "Ma première playlist")
        pls = playlists()
    ids = [p["id"] for p in pls]
    if e.get("playlist_active") not in ids:
        e.playlist_active = ids[0]
    nom = next(p["nom"] for p in pls if p["id"] == e.playlist_active)
    return e.playlist_active, nom


def ajouter(track_id):
    pid, _ = playlist_active()
    donnees.ajouter_morceau(db(), uid(), pid, track_id)


def aimes():
    return set(donnees.aimes(db(), uid()))


def morceaux(track_ids):
    """DataFrame des morceaux, dans l'ordre des ids donnés."""
    df = moteur().df
    sous = df[df["track_id"].isin(track_ids)].set_index("track_id")
    return sous.loc[[t for t in track_ids if t in sous.index]].reset_index()


def ip_locale():
    """Adresse de ce PC sur le réseau local (Wi-Fi), ex. 192.168.1.20."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))      # aucun paquet n'est envoyé
            return s.getsockname()[0]
    except OSError:
        return None


def adresse_swime():
    """Adresse de Swime joignable par les autres appareils (pour les liens et QR codes)."""
    from swime import config
    from urllib.parse import urlsplit
    if config.URL_PUBLIQUE:
        return config.URL_PUBLIQUE.rstrip("/")
    morceaux = urlsplit(str(st.context.url))
    hote, port = morceaux.hostname or "localhost", morceaux.port
    if hote in ("localhost", "127.0.0.1", "::1"):
        hote = ip_locale() or hote               # localhost ne marche que sur ce PC
    return f"{morceaux.scheme or 'http'}://{hote}{f':{port}' if port else ''}"


def lien_public(jeton):
    return f"{adresse_swime()}/?pl={jeton}"


# -- Recherche et aperçu vidéo YouTube -----------------------------------------
@st.cache_data(ttl=86400, show_spinner=False)
def _rechercher_clips_youtube(titre, artistes, api_key):
    """Retourne les vidéos intégrables; la recherche est mise en cache 24 heures."""
    try:
        reponse = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet",
                "q": f"{titre} {artistes} official music video clip officiel",
                "type": "video",
                "videoEmbeddable": "true",
                "regionCode": "FR",
                "maxResults": 5,
                "key": api_key,
            },
            timeout=10,
        )
        if reponse.status_code == 403:
            return [], "Quota de recherche atteint, clé invalide ou API YouTube non activée."
        reponse.raise_for_status()
        items = reponse.json().get("items", [])
    except requests.Timeout:
        return [], "La recherche YouTube a dépassé le délai. Réessaie dans un instant."
    except requests.RequestException:
        return [], "YouTube ne répond pas pour le moment. Réessaie plus tard."

    videos = []
    for item in items:
        identifiant = item.get("id", {}).get("videoId", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", identifiant):
            continue
        extrait = item.get("snippet", {})
        videos.append({
            "id": identifiant,
            "titre": extrait.get("title", "Clip YouTube"),
            "chaine": extrait.get("channelTitle", "Chaîne YouTube"),
        })
    return videos, None


def _cle_youtube():
    try:
        return str(st.secrets.get("YOUTUBE_API_KEY", "")).strip()
    except Exception:
        return ""


@st.dialog("Aperçu du clip", width="large", icon=":material/movie:")
def _dialogue_clip(spotify_id, titre, artistes):
    st.markdown(f"### {titre}\n{artistes}")
    api_key = _cle_youtube()
    if not api_key:
        st.info("La clé YouTube n'est pas encore configurée dans Swime.")
        st.markdown("Dans `C:/wamp64/www/SYSTEM_R/swime/.streamlit/secrets.toml`, ajoute :")
        st.code('YOUTUBE_API_KEY = "ta_cle_api"', language="toml")
        st.caption("Garde cette clé privée : ne l'envoie pas dans le chat et ne la publie pas sur GitHub.")
        st.link_button("Écouter sur Spotify",
                       f"https://open.spotify.com/track/{quote(spotify_id)}")
        return

    with st.spinner("Recherche des clips YouTube…"):
        videos, erreur = _rechercher_clips_youtube(titre, artistes, api_key)
    if erreur:
        st.warning(erreur)
        return
    if not videos:
        st.info("Aucun clip YouTube intégrable trouvé pour ce morceau.")
        return

    index = st.selectbox(
        "Choisis le clip",
        options=list(range(len(videos))),
        format_func=lambda i: f"{videos[i]['titre']} · {videos[i]['chaine']}",
        key=f"clip_youtube_{spotify_id}",
    )
    video = videos[index]
    st.iframe(f"https://www.youtube-nocookie.com/embed/{video['id']}",
              height=405, alt=f"Clip YouTube : {video['titre']}")
    st.caption(f"Vidéo publiée par : {video['chaine']}")
    c1, c2 = st.columns(2)
    c1.link_button("Ouvrir sur YouTube", f"https://www.youtube.com/watch?v={video['id']}",
                   width="stretch")
    c2.link_button("Écouter sur Spotify",
                   f"https://open.spotify.com/track/{quote(spotify_id)}", width="stretch")


def ouvrir_apercu_clip(track_id, titre, artistes):
    """Ouvre la recherche YouTube et le lecteur vidéo intégré du morceau."""
    identifiant = str(track_id or "").strip()
    match = re.search(r"(?:track/|spotify:track:)([A-Za-z0-9]+)", identifiant)
    spotify_id = match.group(1) if match else identifiant
    if not re.fullmatch(r"[A-Za-z0-9]{22}", spotify_id):
        st.warning("Ce morceau n'a pas d'identifiant Spotify valide pour afficher son aperçu.")
        return
    _dialogue_clip(spotify_id, str(titre), str(artistes).replace(";", ", "))


# -- En cours d'écoute -----------------------------------------------------------
def ecouter(track_id):
    """Lance un son : il passe dans la barre « En cours d'écoute » et dans l'historique."""
    st.session_state.en_cours = track_id
    st.session_state.barre_ouverte = True
    st.session_state.reprise = False
    if uid() is not None:
        donnees.enregistrer_ecoute(db(), uid(), track_id)


def _bouton_ecouter(tid, cle, libelle="Écouter"):
    en_cours = st.session_state.get("en_cours") == tid
    if st.button("En cours" if en_cours else libelle, key=cle, width="stretch",
                 icon=":material/graphic_eq:" if en_cours else ":material/play_arrow:",
                 type="primary" if en_cours else "secondary",
                 help="Écouter ce son dans la barre en bas de l'écran"):
        ecouter(tid)
        st.rerun()


CSS_BARRE = """
<style>
.st-key-sw_barre_ecoute {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 999990;
  background: rgba(11, 11, 26, 0.94); backdrop-filter: blur(16px);
  border-top: 1px solid color-mix(in srgb, var(--sw-accent) 45%, #2A2A4A);
  box-shadow: 0 -10px 40px rgba(0, 0, 0, 0.45);
  padding: 10px 28px 8px;
}
.st-key-sw_barre_ecoute [data-testid="stHorizontalBlock"] { align-items: center; }
.sw-barre-etiquette { font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase;
  color: var(--sw-accent); margin: 0; }
.sw-barre-titre { font-weight: 600; color: var(--sw-texte); margin: 2px 0 0; font-size: 1rem;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sw-barre-artiste { color: var(--sw-doux); margin: 0; font-size: 0.85rem;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.st-key-sw_barre_ecoute iframe { border-radius: 12px; }
/* place en bas de page pour que la barre ne cache pas le contenu */
[data-testid="stMain"] .block-container { padding-bottom: 140px; }
</style>
"""


def barre_ecoute():
    """
    Barre fixée en bas de toutes les pages : le son en cours, son lecteur Spotify,
    j'aime / ajout à la playlist, et l'historique « Écoutés récemment ».
    À appeler dans app.py AVANT navigation.run() : elle reste ainsi au même endroit
    d'une page à l'autre, et la musique continue quand on change de page.
    """
    e = st.session_state
    tid = e.get("en_cours")
    if not tid or not e.get("barre_ouverte", True):
        return
    infos = morceaux([tid])
    if infos.empty:
        return
    m = infos.iloc[0]
    st.markdown(CSS_BARRE, unsafe_allow_html=True)
    with st.container(key="sw_barre_ecoute"):
        c_info, c_lecteur, c_actions = st.columns([2.2, 5, 2.6], gap="medium")
        with c_info:
            etiquette = (icone("replay") + " Reprendre l\'écoute" if e.get("reprise")
                         else icone("graphic_eq") + " En cours d\'écoute")
            st.markdown(f'<p class="sw-barre-etiquette">{etiquette}</p>'
                        f'<p class="sw-barre-titre" title="{_html(m["track_name"])}">'
                        f'{_html(m["track_name"])}</p>'
                        f'<p class="sw-barre-artiste">'
                        f'{_html(str(m["artists"]).replace(";", ", "))}</p>',
                        unsafe_allow_html=True)
        with c_lecteur:
            st.iframe(f"https://open.spotify.com/embed/track/{tid}?theme=0", height=80)
        with c_actions:
            a1, a2, a3, a4 = st.columns(4)
            if uid() is not None:
                aime = tid in aimes()
                if a1.button("", icon=":material/favorite:", key="barre_aime", width="stretch",
                             type="primary" if aime else "secondary",
                             help="Retirer des j'aime" if aime else "J'aime"):
                    donnees.basculer_aime(db(), uid(), tid)
                    st.rerun()
                pid, nom_pl = playlist_active()
                deja = tid in donnees.morceaux_playlist(db(), uid(), pid)
                if a2.button("", icon=":material/playlist_add_check:" if deja else ":material/playlist_add:",
                             key="barre_ajout", width="stretch",
                             disabled=deja, help=f"Ajouter à « {nom_pl} »"):
                    ajouter(tid)
                    st.toast(f"Ajouté à « {nom_pl} »", icon=":material/queue_music:")
                    st.rerun()
                with a3.popover("", icon=":material/history:", help="Écoutés récemment"):
                    st.markdown("**Écoutés récemment**")
                    recents = morceaux(donnees.ecoutes_recentes(db(), uid(), 10))
                    for i, r in recents.iterrows():
                        t, b = st.columns([5, 1])
                        t.markdown(f"**{r['track_name']}**  \n"
                                   f"{str(r['artists']).replace(';', ', ')}")
                        if b.button("", icon=":material/play_arrow:", key=f"barre_recent_{i}_{r['track_id']}",
                                    disabled=r["track_id"] == tid):
                            ecouter(r["track_id"])
                            st.rerun()
            if a4.button("", icon=":material/close:", key="barre_fermer", width="stretch",
                         help="Fermer la barre"):
                e.barre_ouverte = False
                st.rerun()


def _html(texte):
    import html
    return html.escape(str(texte), quote=True)


# -- Cartes -------------------------------------------------------------------
def grille(resultats, humeur=None, prefixe="g", colonnes=3, lecteur=True):
    """
    Affiche les morceaux en cartes : Écouter (ouvre le son dans la barre du bas),
    aperçu du clip, j'aime et ajout à la playlist. Le paramètre `lecteur` est gardé pour compatibilité :
    il n'y a plus un lecteur par carte, mais un seul, dans la barre « En cours d'écoute ».
    """
    connecte = uid() is not None
    mes_aimes = aimes() if connecte else set()
    if connecte:
        pid, nom_pl = playlist_active()
        dans_pl = set(donnees.morceaux_playlist(db(), uid(), pid))
    cols = st.columns(colonnes)
    for i, (_, m) in enumerate(resultats.iterrows()):
        with cols[i % colonnes]:
            raisons = m.get("raisons", None)
            raisons = raisons if isinstance(raisons, list) else [("genre", m["genre"])]
            raisons = [(t, f"{humeur_label(humeur)} {txt}" if t == "humeur" and humeur else txt)
                       for t, txt in raisons]
            st.markdown(carte_morceau(m["track_name"], m["artists"], raisons, m.get("match"),
                                      m.get("year")), unsafe_allow_html=True)
            c_ecoute, c_clip = st.columns(2)
            with c_ecoute:
                _bouton_ecouter(m["track_id"], f"{prefixe}e{m['track_id']}")
            if c_clip.button("Clip", icon=":material/movie:", key=f"{prefixe}clip{m['track_id']}",
                             width="stretch", help="Aperçu du clip"):
                ouvrir_apercu_clip(m["track_id"], m["track_name"], m["artists"])
            if not connecte:
                continue
            b1, b2 = st.columns(2)
            tid = m["track_id"]
            if b1.button("Aimé" if tid in mes_aimes else "J'aime", icon=":material/favorite:",
                         type="primary" if tid in mes_aimes else "secondary", key=f"{prefixe}l{tid}",
                         width="stretch"):
                donnees.basculer_aime(db(), uid(), tid)
                st.rerun()
            deja = tid in dans_pl
            if b2.button("Ajouté" if deja else "Playlist",
                         icon=":material/playlist_add_check:" if deja else ":material/playlist_add:",
                         key=f"{prefixe}p{tid}",
                         width="stretch", disabled=deja, help=f"Ajouter à « {nom_pl} »"):
                ajouter(tid)
                st.toast(f"Ajouté à « {nom_pl} »", icon=":material/queue_music:")
                st.rerun()
