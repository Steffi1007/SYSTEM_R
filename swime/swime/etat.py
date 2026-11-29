"""
État partagé entre les pages de Swime : moteur, profil, playlists, morceaux aimés,
et l'affichage des cartes de morceaux (utilisé par plusieurs pages).
"""

import hashlib
import pickle
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from swime import donnees
from swime.moteur import MoteurSwime
from swime.sources import construire_catalogue, lister_fichiers
from swime.theme import HUMEURS, carte_morceau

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
        st.error(f"🔌 {err}")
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
    pls = donnees.mes_playlists(db(), identifiant)
    e.playlist_active = pls[0]["id"] if pls else None


def deconnecter():
    for cle in list(st.session_state.keys()):
        del st.session_state[cle]


def sauvegarder_profil():
    e = st.session_state
    profil = {"genres": list(e.genres), "humeur": e.humeur, "decouverte": e.decouverte,
              "max_artiste": e.get("max_artiste", "Illimité")}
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


# -- Cartes -------------------------------------------------------------------
def grille(resultats, humeur=None, prefixe="g", colonnes=3, lecteur=True):
    """Affiche les morceaux en cartes avec lecteur Spotify, ❤️ et ➕."""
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
            if lecteur:
                st.iframe(f"https://open.spotify.com/embed/track/{m['track_id']}?theme=0",
                          height=80)
            if not connecte:
                continue
            b1, b2 = st.columns(2)
            tid = m["track_id"]
            if b1.button("💖 Aimé" if tid in mes_aimes else "❤️ J'aime", key=f"{prefixe}l{tid}",
                         width="stretch"):
                donnees.basculer_aime(db(), uid(), tid)
                st.rerun()
            deja = tid in dans_pl
            if b2.button("✔ Ajouté" if deja else "➕ Playlist", key=f"{prefixe}p{tid}",
                         width="stretch", disabled=deja, help=f"Ajouter à « {nom_pl} »"):
                ajouter(tid)
                st.toast(f"Ajouté à « {nom_pl} »", icon="🎶")
                st.rerun()
