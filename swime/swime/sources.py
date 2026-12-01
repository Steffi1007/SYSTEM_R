"""
Fusion de plusieurs datasets en un seul catalogue pour Swime.

Swime lit tous les CSV de data/ et de data/sources/ et reconnaît chaque fichier
par ses COLONNES (pas par son nom) :

  - « morceaux avec genre »   : track_id, track_name, track_genre ...   (dataset d'origine, 114 genres)
  - « morceaux »              : id, name, artists, year ...             (data.csv, 1921-2020, sans genre)
  - « genres des artistes »   : artists, genres                         (data_w_genres.csv)
  - « profils des genres »    : genres + caractéristiques audio         (data_by_genres.csv)
  - « évolution par année »   : year + caractéristiques audio           (data_by_year.csv)
  - « profils des artistes »  : artists, count (sans genres)            (data_by_artist.csv)
  - « tops Spotify »          : spotify_id, daily_rank, country ...     (Top Spotify Songs in 73
                                Countries, Kaggle) -> musique actuelle, marquée « tendance »

Étapes :
  1. Les morceaux sans genre récupèrent les genres de leurs artistes (data_w_genres).
  2. Les ~3 000 genres très précis (« french hip hop », « dance pop »...) sont ramenés
     aux 114 genres de Swime : par les mots du nom, puis par des règles, puis, en dernier
     recours, par le genre de Swime dont le profil audio est le plus proche.
  3. Tout est mis au même format puis empilé ; le moteur supprime ensuite les doublons
     (même track_id, ou même titre + artiste) en gardant tous les genres.
"""

import ast
from functools import lru_cache
import unicodedata
import re
from pathlib import Path

import numpy as np
import pandas as pd

AUDIO = ["danceability", "energy", "loudness", "speechiness", "acousticness",
         "instrumentalness", "liveness", "valence", "tempo"]

GENRES_SWIME = [
    "acoustic", "afrobeat", "alt-rock", "alternative", "ambient", "anime", "black-metal",
    "bluegrass", "blues", "brazil", "breakbeat", "british", "cantopop", "chicago-house",
    "children", "chill", "classical", "club", "comedy", "country", "dance", "dancehall",
    "death-metal", "deep-house", "detroit-techno", "disco", "disney", "drum-and-bass", "dub",
    "dubstep", "edm", "electro", "electronic", "emo", "folk", "forro", "french", "funk",
    "garage", "german", "gospel", "goth", "grindcore", "groove", "grunge", "guitar", "happy",
    "hard-rock", "hardcore", "hardstyle", "heavy-metal", "hip-hop", "honky-tonk", "house", "idm",
    "indian", "indie", "indie-pop", "industrial", "iranian", "j-dance", "j-idol", "j-pop",
    "j-rock", "jazz", "k-pop", "kids", "latin", "latino", "malay", "mandopop", "metal",
    "metalcore", "minimal-techno", "mpb", "new-age", "opera", "pagode", "party", "piano", "pop",
    "pop-film", "power-pop", "progressive-house", "psych-rock", "punk", "punk-rock", "r-n-b",
    "reggae", "reggaeton", "rock", "rock-n-roll", "rockabilly", "romance", "sad", "salsa",
    "samba", "sertanejo", "show-tunes", "singer-songwriter", "ska", "sleep", "songwriter",
    "soul", "spanish", "study", "swedish", "synth-pop", "tango", "techno", "trance", "trip-hop",
    "turkish", "world-music",
]
# Genres de Swime qui décrivent une ambiance plutôt qu'un style : jamais attribués par les mots
GENRES_AMBIANCE = {"happy", "sad", "party", "sleep", "study", "chill", "romance", "groove",
                   "guitar", "club", "kids", "children", "songwriter"}

# Règles : un mot-clé dans le genre précis -> genres de Swime
REGLES = [
    (("rap", "trap", "drill", "grime", "boom bap", "crunk"), ["hip-hop"]),
    (("r&b", "urban contemporary", "quiet storm", "new jack swing", "neo soul"), ["r-n-b", "soul"]),
    (("motown", "northern soul", "southern soul", "funk"), ["soul", "funk"]),
    (("adult standards", "lounge", "easy listening", "big band", "swing", "bebop", "bop",
      "stride", "ragtime", "dixieland", "cabaret", "torch song"), ["jazz"]),
    (("bossa nova",), ["jazz", "brazil", "mpb"]),
    (("mellow gold", "yacht rock", "heartland"), ["rock", "pop"]),
    (("permanent wave", "post-punk", "shoegaze", "britpop", "madchester"), ["alternative"]),
    (("new wave", "new romantic", "synthpop", "synthwave"), ["synth-pop"]),
    (("orchestra", "baroque", "early music", "romantic era", "impressionism", "choral",
      "chamber", "requiem", "string quartet", "early romantic", "late romantic", "classical era",
      "post-romantic", "neoclassicism", "minimalism", "serialism", "avant-garde"), ["classical"]),
    (("regional mexican", "ranchera", "mariachi", "banda", "norteno", "corrido", "cumbia",
      "bachata", "merengue", "bolero", "tejano", "nueva trova", "son cubano", "trova"),
      ["latin"]),
    (("chanson", "variete francaise", "francoton", "rap francais"), ["french"]),
    (("schlager", "deutsch", "neue deutsche"), ["german"]),
    (("cantautor", "folk-pop"), ["singer-songwriter"]),
    (("bollywood", "filmi", "desi", "carnatic", "hindustani"), ["indian"]),
    (("hollywood", "soundtrack", "movie tunes", "broadway", "west end"), ["pop-film", "show-tunes"]),
    (("christian", "worship", "ccm", "spiritual"), ["gospel"]),
    (("eurodance", "eurobeat", "hi-nrg"), ["dance"]),
    (("lo-fi", "lofi", "chillhop", "chillwave"), ["chill"]),
    (("meditation", "healing", "relaxative"), ["new-age", "sleep"]),
    (("children", "kindermusik", "nursery", "kids"), ["children", "kids"]),
    (("psychedelic", "acid rock", "space rock", "stoner"), ["psych-rock"]),
    (("doo-wop", "rock-and-roll", "rock and roll", "brill building"), ["rock-n-roll"]),
    (("nashville", "outlaw", "cowboy", "western swing"), ["country"]),
    (("italian", "canzone"), ["world-music"]),
    (("j-", "japanese", "anime", "vocaloid", "visual kei"), ["j-pop"]),
    (("korean", "k-indie", "k-rap"), ["k-pop"]),
    (("mandarin", "c-pop", "taiwan"), ["mandopop"]),
    (("arab", "rai", "persian", "greek", "balkan", "afro", "highlife", "soukous", "kizomba",
      "zouk", "fado", "flamenco", "celtic", "polka", "klezmer"), ["world-music"]),
    (("sertanej", "forro", "axe", "pagode", "samba", "funk carioca"), ["brazil"]),
    (("dancehall", "reggae", "rocksteady", "ska", "dub"), ["reggae"]),
    (("vocal", "crooner", "torch"), ["jazz"]),
]


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------
def lire_liste(texte):
    """"['A', 'B']" -> ['A', 'B'] (tolère les guillemets bizarres)."""
    if not isinstance(texte, str):
        return []
    texte = texte.strip()
    if not texte.startswith("["):
        return [texte] if texte else []
    try:
        return [str(x) for x in ast.literal_eval(texte)]
    except (ValueError, SyntaxError):
        return [m.strip(" '\"") for m in re.findall(r"'([^']*)'|\"([^\"]*)\"", texte) for m in m if m]


def detecter_type(colonnes):
    c = set(colonnes)
    if {"spotify_id", "name", "artists", "country"} <= c and ({"daily_rank", "snapshot_date"} & c):
        return "tendances"
    if {"track_id", "track_name", "track_genre"} <= c:
        return "morceaux_genre"
    if {"id", "name", "artists", "year"} <= c:
        return "morceaux"
    if {"artists", "genres"} <= c:
        return "genres_artistes"
    if "genres" in c and set(AUDIO) <= c:
        return "profils_genres"
    if "year" in c and set(AUDIO) <= c:
        return "par_annee"
    if {"artists", "count"} <= c:
        return "par_artiste"
    return None


def lister_fichiers(dossier_data):
    dossier_data = Path(dossier_data)
    fichiers = sorted(dossier_data.glob("*.csv")) + sorted(dossier_data.glob("sources/*.csv"))
    trouves = {}
    for f in fichiers:
        try:
            colonnes = pd.read_csv(f, nrows=0).columns
        except Exception:
            continue
        type_ = detecter_type(colonnes)
        if type_:
            trouves.setdefault(type_, []).append(f)
    return trouves


# ---------------------------------------------------------------------------
# Genres précis -> genres de Swime
# ---------------------------------------------------------------------------
def _par_les_mots(genre_fin):
    texte = " " + genre_fin.lower().replace("-", " ").replace("&", " n ") + " "
    trouves = []
    for g in GENRES_SWIME:
        if g in GENRES_AMBIANCE:
            continue
        if " " + g.replace("-", " ") + " " in texte:
            trouves.append(g)
    return trouves


def _par_les_regles(genre_fin):
    g = genre_fin.lower()
    trouves = []
    for mots, cibles in REGLES:
        if any(m in g for m in mots):
            trouves += cibles
    return trouves


def associer_genres(genres_fins, profils_fins=None, profils_swime=None):
    """{genre précis: [genres de Swime]} + statistiques sur la méthode utilisée."""
    association, stats = {}, {"mots": 0, "regles": 0, "audio": 0, "aucun": 0}
    for gf in genres_fins:
        cibles = _par_les_mots(gf) or []
        methode = "mots" if cibles else None
        if not cibles:
            cibles = _par_les_regles(gf)
            methode = "regles" if cibles else None
        if (not cibles and profils_fins is not None and profils_swime is not None
                and gf in profils_fins.index):
            # dernier recours : le genre de Swime au son le plus proche
            moy, ecart = profils_swime.mean(), profils_swime.std().replace(0, 1)
            a = ((profils_fins.loc[gf] - moy) / ecart).to_numpy()
            b = ((profils_swime - moy) / ecart).to_numpy()
            sims = b @ a / (np.linalg.norm(b, axis=1) * np.linalg.norm(a) + 1e-9)
            cibles = [profils_swime.index[int(np.argmax(sims))]]
            methode = "audio"
        association[gf] = sorted(set(cibles))
        stats[methode or "aucun"] += 1
    return association, stats


# ---------------------------------------------------------------------------
# Construction du catalogue
# ---------------------------------------------------------------------------
def construire_catalogue(dossier_data):
    """
    Renvoie (morceaux, extras, rapport) :
      morceaux : DataFrame au format du dataset d'origine (une ligne par morceau ET par genre)
                 + colonne year
      extras   : {"par_annee": DataFrame ou None}
      rapport  : liste de dicts décrivant ce qui a été fait de chaque fichier
    """
    fichiers = lister_fichiers(dossier_data)
    rapport, morceaux, extras = [], [], {"par_annee": None}

    # 1. Dataset(s) d'origine, déjà avec les genres de Swime
    for f in fichiers.get("morceaux_genre", []):
        df = pd.read_csv(f)
        df = df.drop(columns=[c for c in df.columns if c.startswith("Unnamed")])
        df["genre_principal"] = df["track_genre"]
        df["source"] = f.name
        morceaux.append(df)
        rapport.append({"fichier": f.name, "type": "Morceaux avec genre",
                        "lignes": len(df), "utilisees": len(df),
                        "detail": f"{df['track_id'].nunique():,} morceaux, "
                                  f"{df['track_genre'].nunique()} genres"})

    profils_swime = (pd.concat(morceaux).groupby("track_genre")[AUDIO].mean()
                     if morceaux else None)
    if profils_swime is not None:     # les genres « ambiance » ne servent pas de style
        profils_swime = profils_swime.drop(index=list(GENRES_AMBIANCE), errors="ignore")

    # 2. Genres des artistes + profils des genres précis
    artiste_genres = {}
    for f in fichiers.get("genres_artistes", []):
        df = pd.read_csv(f, usecols=["artists", "genres"])
        for a, g in zip(df["artists"], df["genres"]):
            liste = lire_liste(g)
            if liste:
                artiste_genres.setdefault(a, set()).update(liste)
        rapport.append({"fichier": f.name, "type": "Genres des artistes", "lignes": len(df),
                        "utilisees": sum(1 for v in artiste_genres.values() if v),
                        "detail": "sert à retrouver le genre des morceaux"})
    profils_fins = None
    for f in fichiers.get("profils_genres", []):
        profils_fins = pd.read_csv(f).set_index("genres")[AUDIO]
        rapport.append({"fichier": f.name, "type": "Profils des genres précis",
                        "lignes": len(profils_fins), "utilisees": len(profils_fins),
                        "detail": "sert à classer les genres précis inconnus"})

    # 3. Morceaux sans genre (data.csv) -> genres via les artistes
    for f in fichiers.get("morceaux", []):
        df = pd.read_csv(f)
        df["arts"] = df["artists"].map(lire_liste)
        fins = df["arts"].map(lambda arts: sorted({g for a in arts
                                                   for g in artiste_genres.get(a, ())}))
        tous_fins = sorted({g for gs in fins for g in gs})
        association, stats = associer_genres(tous_fins, profils_fins, profils_swime)
        # Tous les genres de Swime du morceau, le plus représenté en premier
        def genres_tries(gs):
            votes = {}
            for g in gs:
                for s in association.get(g, []):
                    votes[s] = votes.get(s, 0) + 1
            return sorted(votes, key=lambda s: (-votes[s], s))
        df["track_genre"] = fins.map(genres_tries)
        df["genre_principal"] = df["track_genre"].str[0]
        sans_genre = int((df["track_genre"].str.len() == 0).sum())
        df = df[df["track_genre"].str.len() > 0]

        df = df.rename(columns={"id": "track_id", "name": "track_name"})
        df["artists"] = df["arts"].map(";".join)
        df["album_name"] = ""
        df["explicit"] = df["explicit"].astype(bool)
        df["source"] = f.name
        df = df.explode("track_genre")
        morceaux.append(df.drop(columns=["arts", "release_date"], errors="ignore"))
        rapport.append({
            "fichier": f.name, "type": "Morceaux (sans genre)", "lignes": len(fins),
            "utilisees": df["track_id"].nunique(),
            "detail": (f"{sans_genre:,} écartés (artiste sans genre connu) · "
                       f"{len(tous_fins):,} genres précis ramenés aux genres de Swime "
                       f"({stats['mots']} par le nom, {stats['regles']} par règles, "
                       f"{stats['audio']} par le son)")})

    # 4. Tops Spotify actuels (musique « tendance »)
    for f in fichiers.get("tendances", []):
        df, detail = _charger_tendances(f, morceaux)
        if df is not None:
            morceaux.append(df)
        rapport.append({"fichier": f.name, "type": "Tops Spotify (tendances)",
                        "lignes": detail["lignes"], "utilisees": detail["morceaux"],
                        "detail": detail["texte"]})

    for f in fichiers.get("par_annee", []):
        extras["par_annee"] = pd.read_csv(f).sort_values("year")
        rapport.append({"fichier": f.name, "type": "Évolution par année",
                        "lignes": len(extras["par_annee"]),
                        "utilisees": len(extras["par_annee"]),
                        "detail": "graphique « 100 ans de musique » (Explorer)"})
    for f in fichiers.get("par_artiste", []):
        rapport.append({"fichier": f.name, "type": "Profils des artistes",
                        "lignes": sum(1 for _ in open(f, encoding="utf-8", errors="ignore")) - 1,
                        "utilisees": 0,
                        "detail": "non utilisé : déjà calculable à partir des morceaux"})

    if not morceaux:
        return None, extras, rapport
    tout = pd.concat(morceaux, ignore_index=True)
    if "tendance" not in tout:
        tout["tendance"] = False
    tout["tendance"] = tout["tendance"].fillna(False).astype(bool)
    if "pays_top" not in tout:
        tout["pays_top"] = ""
    tout["pays_top"] = tout["pays_top"].fillna("")

    # L'année connue d'un morceau est donnée à toutes ses lignes (même venant d'un autre fichier)
    if "year" in tout:
        annees = tout.dropna(subset=["year"]).groupby("track_id")["year"].first()
        tout["year"] = tout["track_id"].map(annees)
    else:
        tout["year"] = np.nan
    return tout, extras, rapport


# ---------------------------------------------------------------------------
# Tops Spotify actuels
# ---------------------------------------------------------------------------
# Genre donné à un morceau d'un top national quand on ne connaît pas son artiste
GENRE_PAYS = {
    "FR": "french", "BE": "french", "CH": "french", "DE": "german", "AT": "german",
    "ES": "spanish", "BR": "brazil", "PT": "world-music", "KR": "k-pop", "JP": "j-pop",
    "IN": "indian", "TR": "turkish", "SE": "swedish", "GB": "british", "IE": "british",
    "NG": "afrobeat", "ZA": "afrobeat", "KE": "afrobeat", "MA": "world-music",
    "EG": "world-music", "MY": "malay", "TW": "mandopop", "HK": "cantopop",
    **{p: "latin" for p in ["MX", "AR", "CO", "CL", "PE", "EC", "VE", "UY", "PY", "BO", "DO",
                            "GT", "HN", "SV", "NI", "CR", "PA"]},
}


def _charger_tendances(fichier, morceaux_existants):
    brut = pd.read_csv(fichier, low_memory=False)
    detail = {"lignes": len(brut), "morceaux": 0, "texte": ""}
    brut = brut.dropna(subset=["spotify_id", "name", "artists"] + AUDIO)
    if brut.empty:
        detail["texte"] = "aucune ligne avec les caractéristiques audio"
        return None, detail

    # Une ligne par morceau : meilleur classement, pays où il est classé, popularité max
    brut["country"] = brut["country"].fillna("MONDE").astype(str)
    agg = brut.sort_values("snapshot_date").groupby("spotify_id").agg(
        name=("name", "last"), artists=("artists", "last"), album_name=("album_name", "last"),
        album_release_date=("album_release_date", "last"), popularity=("popularity", "max"),
        is_explicit=("is_explicit", "last"), duration_ms=("duration_ms", "last"),
        meilleur_rang=("daily_rank", "min"),
        pays_top=("country", lambda s: ",".join(sorted(set(s)))),
        **{c: (c, "last") for c in AUDIO + ["key", "mode"] if c in brut})
    agg = agg.reset_index()

    # Genres : ceux que l'on connaît déjà pour l'artiste, sinon d'après le pays du top
    genres_artiste = {}
    if morceaux_existants:
        connus = pd.concat(morceaux_existants, ignore_index=True)[["artists", "track_genre"]]
        connus = connus.assign(a=connus["artists"].astype(str).str.split(";")).explode("a")
        for a, gs in connus.groupby("a")["track_genre"]:
            genres_artiste[a] = list(gs.value_counts().index[:3])

    def genres_du_morceau(ligne):
        artistes = [a.strip() for a in str(ligne["artists"]).split(",")]
        genres = [g for a in artistes for g in genres_artiste.get(a, [])]
        if not genres:
            pays = [p for p in ligne["pays_top"].split(",") if p in GENRE_PAYS]
            genres = [GENRE_PAYS[pays[0]]] if pays else ["pop"]
            genres.append("hip-hop" if ligne["speechiness"] > 0.15 else "pop")
        return list(dict.fromkeys(genres))

    agg["track_genre"] = agg.apply(genres_du_morceau, axis=1)
    agg["genre_principal"] = agg["track_genre"].str[0]
    agg["artists"] = agg["artists"].astype(str).str.replace(r"\s*,\s*", ";", regex=True)
    agg["year"] = pd.to_datetime(agg["album_release_date"], errors="coerce").dt.year
    agg = agg.rename(columns={"spotify_id": "track_id", "name": "track_name",
                              "is_explicit": "explicit"})
    agg["explicit"] = agg["explicit"].astype(str).str.lower().isin(["true", "1"])
    agg["tendance"] = True
    agg["source"] = fichier.name
    agg = agg.drop(columns=["album_release_date", "meilleur_rang"]).explode("track_genre")

    nb = agg["track_id"].nunique()
    pays = sorted({p for ps in agg["pays_top"] for p in ps.split(",")})
    dates = brut["snapshot_date"].dropna().astype(str)
    detail.update(morceaux=nb, texte=f"{nb:,} morceaux des tops de {len(pays)} pays "
                                     f"(du {dates.min()} au {dates.max()})")
    return agg, detail


# ---------------------------------------------------------------------------
# Nombre d'écoutes Spotify : deux sources historiques (facultatives).
# Cette information est uniquement destinée à l'affichage, pas au classement.
# ---------------------------------------------------------------------------
def _normaliser_streams(texte):
    texte = unicodedata.normalize("NFKC", str(texte)).casefold()
    texte = texte.replace("’", "'").replace("–", "-").replace("—", "-")
    return " ".join(texte.split())


def _cle_streams(titre, artistes):
    # Le catalogue Swime sépare les artistes par des points-virgules ;
    # le CSV Kaggle utilise généralement des virgules.
    noms = [_normaliser_streams(a) for a in re.split(r"[;,]", str(artistes))]
    return _normaliser_streams(titre), tuple(sorted(a for a in noms if a))


@lru_cache(maxsize=4)
def _index_streams(fichier, modification, taille):
    """Lit le CSV une fois, puis le recharge si le fichier change."""
    for encodage in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(fichier, dtype=str, encoding=encodage)
            break
        except UnicodeDecodeError:
            continue
        except (OSError, ValueError, pd.errors.ParserError):
            return {}
    else:
        return {}
    colonnes = {_normaliser_streams(c): c for c in df.columns}
    titre = colonnes.get("track") or colonnes.get("track_name")
    artiste = colonnes.get("artist") or colonnes.get("artists")
    streams = colonnes.get("spotify streams") or colonnes.get("spotify_streams") or colonnes.get("streams")
    if not all((titre, artiste, streams)):
        return {}
    index, ambigus = {}, set()
    for t, a, n in df[[titre, artiste, streams]].dropna().itertuples(index=False, name=None):
        nombre = re.sub(r"[,\s]", "", str(n))
        if not re.fullmatch(r"[0-9]+", nombre):
            continue
        cle = _cle_streams(t, a)
        if not cle[0] or not cle[1]:
            continue
        valeur = int(nombre)
        # En cas de doublons contradictoires, ne pas inventer de chiffre.
        if cle in index and index[cle] != valeur:
            ambigus.add(cle)
        index[cle] = valeur
    return {cle: valeur for cle, valeur in index.items() if cle not in ambigus}


def infos_streams_spotify(titre, artistes, dossier_data=None):
    """Renvoie (nombre, source) ou (None, None).

    Priorité au relevé 2024 ; le Top 10 000 complète les titres absents.
    Les chiffres ne sont ni additionnés ni comparés entre sources :
    le périmètre et la date du Top 10 000 ne sont pas confirmés.
    """
    dossier = Path(dossier_data) if dossier_data is not None else Path(__file__).resolve().parent.parent / "data"
    cle = _cle_streams(titre, artistes)
    sources = (
        ("spotify_streams.csv", "2024"),
        ("spotify_streams_top10000.csv", "top10000"),
    )
    for nom, source in sources:
        for fichier in (dossier / nom, dossier / "sources" / nom):
            try:
                infos = fichier.stat()
            except OSError:
                continue
            index = _index_streams(str(fichier), infos.st_mtime_ns, infos.st_size)
            if cle in index:
                return index[cle], source
    return None, None


def nombre_streams_spotify(titre, artistes, dossier_data=None):
    """Compatibilité : renvoie toujours un entier ou None."""
    return infos_streams_spotify(titre, artistes, dossier_data)[0]
