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
from swime.theme import HUMEURS, carte_morceau

DOSSIER_DATA = Path(__file__).resolve().parent.parent / "data"
NOM_DATA = "spotify-tracks-dataset-detailed.csv"


def trouver_dataset():
    """Le CSV dans data/ : le nom attendu, sinon n'importe quel .csv du dossier."""
    attendu = DOSSIER_DATA / NOM_DATA
    if attendu.exists():
        return attendu
    autres = sorted(DOSSIER_DATA.glob("*.csv*"))
    return autres[0] if autres else None


def _empreinte(chemin):
    """Change si le CSV ou le code du moteur change -> le cache est alors refait."""
    code = Path(__file__).with_name("moteur.py").read_bytes()
    infos = f"{chemin.stat().st_size}-{chemin.stat().st_mtime_ns}".encode()
    return hashlib.md5(code + infos).hexdigest()[:12]


@st.cache_resource(show_spinner="Swime se prépare... (le tout premier lancement prend "
                                "environ une minute, les suivants quelques secondes)")
def _charger(chemin):
    chemin = Path(chemin)
    cache = DOSSIER_DATA / f".cache_swime_{_empreinte(chemin)}.pkl"
    if cache.exists():
        try:
            with open(cache, "rb") as f:
                return pickle.load(f)
        except Exception:
            cache.unlink(missing_ok=True)       # cache abîmé : on le refait
    m = MoteurSwime(chemin)
    for ancien in DOSSIER_DATA.glob(".cache_swime_*.pkl"):
        ancien.unlink(missing_ok=True)
    try:
        with open(cache, "wb") as f:
            pickle.dump(m, f, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError:
        pass                                    # pas grave : on n'aura juste pas de cache
    return m


def moteur():
    chemin = trouver_dataset()
    if chemin is None:
        st.error(f"Le fichier du dataset est introuvable.\n\nPlace le fichier CSV Spotify dans "
                 f"ce dossier, puis recharge la page :\n\n`{DOSSIER_DATA}`")
        st.stop()
    return _charger(str(chemin))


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
    e.graine = 0
    pls = donnees.mes_playlists(db(), identifiant)
    e.playlist_active = pls[0]["id"] if pls else None


def deconnecter():
    for cle in list(st.session_state.keys()):
        del st.session_state[cle]


def sauvegarder_profil():
    e = st.session_state
    profil = {"genres": list(e.genres), "humeur": e.humeur, "decouverte": e.decouverte}
    if e.get("_profil_enregistre") != profil:
        donnees.enregistrer_profil(db(), uid(), profil)
        e._profil_enregistre = profil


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


def lien_public(jeton):
    base = str(st.context.url).split("?")[0].rstrip("/")
    base = base.rsplit("/", 1)[0] if base.count("/") > 2 else base   # retire le nom de page
    return f"{base}/?pl={jeton}"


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
            st.markdown(carte_morceau(m["track_name"], m["artists"], raisons, m.get("match")),
                        unsafe_allow_html=True)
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
