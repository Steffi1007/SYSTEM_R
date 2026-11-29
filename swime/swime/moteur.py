"""
Moteur de recommandation de Swime.

Chaque morceau reçoit un score entre 0 et 1 :

    score = w_genre * score_genre + w_humeur * score_humeur
          + w_recherche * score_recherche + w_pop * popularité

- score_genre     : 1 si le morceau est dans un genre de l'utilisateur, sinon
                    la similarité entre son genre et le genre aimé le plus proche
- score_humeur    : proximité du profil audio du morceau avec le profil de l'humeur
- score_recherche : ce que l'utilisateur a tapé (ou dit) : titre, artiste,
                    genre, humeur, situation ("rap pour le sport", "révisions"...)

Les poids s'adaptent automatiquement selon ce qui est renseigné.

Utilisation :
    moteur = MoteurSwime("data/spotify-tracks-dataset-detailed.csv")
    res = moteur.recommander(genres=["pop"], humeur="fete", requete="daft punk")
"""

import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from rapidfuzz import fuzz, process

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
FEATURES = ["danceability", "energy", "loudness", "speechiness", "acousticness",
            "instrumentalness", "liveness", "valence", "tempo"]

# Profils audio cibles des humeurs (valeurs entre 0 et 1).
# tempo_n = tempo / 200, loudness_n = (loudness + 60) / 60
PROFILS_HUMEUR = {
    "fete":          {"danceability": 0.80, "energy": 0.85, "valence": 0.75},
    "joyeux":        {"valence": 0.85, "energy": 0.65, "danceability": 0.65},
    "energique":     {"energy": 0.92, "tempo_n": 0.68, "valence": 0.55},
    "calme":         {"energy": 0.25, "acousticness": 0.75, "tempo_n": 0.45},
    "concentration": {"instrumentalness": 0.80, "speechiness": 0.04, "energy": 0.35},
    "triste":        {"valence": 0.18, "energy": 0.30, "acousticness": 0.60},
    "romantique":    {"valence": 0.50, "energy": 0.40, "acousticness": 0.55, "tempo_n": 0.48},
    "enerve":        {"energy": 0.93, "valence": 0.22, "loudness_n": 0.90},
}

# Mots (sans accents) qui déclenchent une humeur dans la recherche ou la voix
MOTS_HUMEUR = {
    "energique": ["sport", "muscu", "musculation", "courir", "course", "running", "run",
                  "gym", "workout", "energie", "energique", "motivation", "motive",
                  "cardio", "velo"],
    "fete": ["fete", "soiree", "party", "danser", "danse", "boite", "club", "anniversaire",
             "anniv", "apero", "ambiance"],
    "concentration": ["revision", "revisions", "reviser", "etudier", "etude", "study",
                      "travail", "travailler", "bosser", "concentration", "focus",
                      "concentre", "lire", "lecture", "devoirs", "exam", "examen"],
    "calme": ["chill", "calme", "detente", "relax", "relaxer", "dormir", "sommeil", "sleep",
              "zen", "tranquille", "posee", "pose", "repos", "meditation", "crevé", "creve",
              "fatigue", "fatiguee"],
    "triste": ["triste", "sad", "pluie", "nostalgie", "nostalgique", "rupture", "pleurer",
               "melancolie", "melancolique", "deprime", "seul", "seule", "cafard"],
    "joyeux": ["joyeux", "joyeuse", "heureux", "heureuse", "happy", "soleil", "ete",
               "bonne humeur", "content", "contente", "positif", "good vibes", "vacances"],
    "romantique": ["amour", "love", "romantique", "romance", "date", "amoureux",
                   "amoureuse", "couple", "slow", "saint valentin"],
    "enerve": ["enerve", "enervee", "colere", "rage", "vener", "furieux", "furieuse",
               "defouler", "agressif"],
}

# Façons courantes de nommer un genre -> nom du genre dans le dataset
ALIAS_GENRES = {
    "rap": "hip-hop", "hiphop": "hip-hop", "hip hop": "hip-hop", "trap": "hip-hop",
    "rnb": "r-n-b", "r&b": "r-n-b", "r and b": "r-n-b",
    "kpop": "k-pop", "k pop": "k-pop", "jpop": "j-pop", "j pop": "j-pop",
    "jrock": "j-rock", "electro": "electro", "electronique": "electronic",
    "techno": "techno", "classique": "classical", "musique classique": "classical",
    "francais": "french", "francaise": "french", "variete": "french", "chanson francaise": "french",
    "reggaeton": "reggaeton", "latino": "latino", "afro": "afrobeat", "afrobeats": "afrobeat",
    "metal": "metal", "rock": "rock", "pop": "pop", "jazz": "jazz", "blues": "blues",
    "funk": "funk", "soul": "soul", "disco": "disco", "house": "house", "country": "country",
    "drum and bass": "drum-and-bass", "dnb": "drum-and-bass", "lofi": "chill", "lo-fi": "chill",
    "anime": "anime", "manga": "anime", "disney": "disney", "opera": "opera", "piano": "piano",
    "gospel": "gospel", "salsa": "salsa", "samba": "samba", "tango": "tango",
    "bresil": "brazil", "bresilien": "brazil", "espagnol": "spanish", "allemand": "german",
    "turc": "turkish", "indien": "indian", "bollywood": "indian", "iranien": "iranian",
    "suedois": "swedish", "anglais": "british", "punk": "punk", "grunge": "grunge",
    "emo": "emo", "indie": "indie", "folk": "folk", "dubstep": "dubstep", "edm": "edm",
    "trance": "trance", "hardstyle": "hardstyle", "ska": "ska", "dancehall": "dancehall",
}

# Genres du dataset qui sont en fait des humeurs : on les traite comme des humeurs
GENRES_HUMEUR = {"happy", "sad", "party", "sleep", "study", "chill"}

MOTS_VIDES = set("""
le la les un une des de du d l au aux et ou a pour avec sans sur dans en par
mets met moi me mon ma mes je j veux voudrais aimerais envie donne trouve propose
cherche ecouter ecoute musique musiques son sons morceau morceaux chanson chansons
playlist truc trucs genre style quelque chose qui que quoi comme un peu tres plus
bien bon bonne bons stp svp please s il te plait vous tu nous on c est ca
suis es ai as sommes etes ont vraiment trop aujourd hui ce cet cette soir matin
journee nuit temps fait faire besoin mood humeur ambiance quand pendant avant apres
""".split())


def normaliser(texte):
    """Minuscules, sans accents, ponctuation remplacée par des espaces."""
    texte = unicodedata.normalize("NFKD", str(texte).lower())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9&\- ]+", " ", texte).strip()


def normaliser_serie(serie, garder=""):
    """Même chose que normaliser(), mais sur toute une colonne d'un coup (beaucoup plus rapide)."""
    return (serie.astype(str).str.lower().str.normalize("NFKD")
            .str.encode("ascii", "ignore").str.decode("ascii")
            .str.replace(rf"[^a-z0-9&\- {garder}]+", " ", regex=True).str.strip())


def _regrouper(cles, valeurs):
    """{clé: tuple trié des valeurs}, rapide (évite groupby + lambda)."""
    d = {}
    for k, v in zip(cles, valeurs):
        d.setdefault(k, set()).update(v if isinstance(v, tuple) else (v,))
    return {k: tuple(sorted(v)) for k, v in d.items()}


@dataclass
class Requete:
    """Ce que le moteur a compris de la recherche."""
    texte: str = ""
    genres: list = field(default_factory=list)
    humeur: str | None = None
    artiste: str | None = None     # artiste reconnu (même avec une faute de frappe)
    decennie: int | None = None    # ex. 1980 pour « années 80 »
    tendance: bool = False         # « du moment », « tendances », « ce que les jeunes écoutent »
    texte_libre: str = ""          # ce qui reste : titre potentiel

    def resume(self):
        morceaux = []
        if self.genres:
            morceaux.append("Genre : " + ", ".join(self.genres))
        if self.humeur:
            morceaux.append("Humeur : " + self.humeur)
        if self.artiste:
            morceaux.append("Artiste : " + self.artiste)
        if self.decennie:
            morceaux.append("Avant 1980" if self.decennie == -1 else f"Années {self.decennie}")
        if self.tendance:
            morceaux.append("Tendances")
        if self.texte_libre:
            morceaux.append(f"Titre : « {self.texte_libre} »")
        return morceaux


# ---------------------------------------------------------------------------
# Moteur
# ---------------------------------------------------------------------------
class MoteurSwime:
    def __init__(self, source, annees=None, rapport=None):
        """source : chemin d'un CSV, ou DataFrame déjà fusionné (voir swime/sources.py)."""
        self.annees = annees          # évolution par année (graphique), ou None
        self.rapport = rapport or []  # ce qui a été fait de chaque fichier
        self.df = self._charger(source)
        self.genres = sorted({g for gs in self.df["genres"] for g in gs})
        self._preparer_genres()
        self._preparer_recherche()

    # -- Préparation --------------------------------------------------------
    @staticmethod
    def _charger(source):
        brut = source.copy() if isinstance(source, pd.DataFrame) else pd.read_csv(source)
        if "year" not in brut:
            brut["year"] = np.nan
        if "genre_principal" not in brut:
            brut["genre_principal"] = brut["track_genre"]
        if "tendance" not in brut:
            brut["tendance"] = False
        if "pays_top" not in brut:
            brut["pays_top"] = ""
        brut = brut.drop(columns=[c for c in brut.columns if c.startswith("Unnamed")])
        brut = brut.dropna(subset=["track_name", "artists"])

        # Un morceau présent dans plusieurs genres -> une seule ligne avec la liste
        genres = _regrouper(brut["track_id"], brut["track_genre"])
        df = brut.drop_duplicates("track_id").reset_index(drop=True)
        df["genres"] = df["track_id"].map(genres)

        # Même titre + même artiste sur plusieurs albums -> on garde le plus populaire
        df["cle"] = df["track_name"].str.lower().str.strip() + "|" + df["artists"].str.lower()
        genres_par_cle = _regrouper(df["cle"], df["genres"])
        annee_par_cle = df.dropna(subset=["year"]).groupby("cle")["year"].min()
        tendance_par_cle = brut.assign(cle=brut["track_name"].str.lower().str.strip() + "|"
                                       + brut["artists"].str.lower()).groupby("cle")["tendance"].any()
        pays_par_cle = brut[brut["pays_top"] != ""].assign(
            cle=lambda d: d["track_name"].str.lower().str.strip() + "|" + d["artists"].str.lower()
        ).groupby("cle")["pays_top"].first()
        df = df.sort_values("popularity", ascending=False).drop_duplicates("cle")
        df["genres"] = df["cle"].map(genres_par_cle)
        df["year"] = df["cle"].map(annee_par_cle)          # année connue par l'un des fichiers
        df["tendance"] = df["cle"].map(tendance_par_cle).fillna(False).astype(bool)
        df["pays_top"] = df["cle"].map(pays_par_cle).fillna("")
        df["genre"] = df["genre_principal"].where(
            [p in gs for p, gs in zip(df["genre_principal"], df["genres"])], df["genres"].str[0])

        df["tempo_n"] = (df["tempo"] / 200).clip(0, 1)
        df["loudness_n"] = ((df["loudness"] + 60) / 60).clip(0, 1)
        norm = StandardScaler().fit_transform(df[FEATURES])
        df[[f + "_z" for f in FEATURES]] = norm
        return df.reset_index(drop=True)

    def _preparer_genres(self):
        cols = [f + "_z" for f in FEATURES]
        lignes = self.df[["genres"] + cols].explode("genres")
        profils = lignes.groupby("genres")[cols].mean()
        self.profils_genres_z = profils
        bruts = ["danceability", "energy", "valence", "acousticness", "instrumentalness",
                 "speechiness", "liveness", "tempo_n"]
        self.profils_genres = (self.df[["genres"] + bruts].explode("genres")
                               .groupby("genres")[bruts].mean())
        sim = cosine_similarity(profils)
        self.sim_genres = pd.DataFrame(np.clip(sim, 0, 1),
                                       index=profils.index, columns=profils.index)

    def _preparer_recherche(self):
        textes = (self.df["track_name"] + " " + self.df["artists"].str.replace(";", " "))
        textes_norm = normaliser_serie(textes)
        self._tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4),
                                      lowercase=False, min_df=2, dtype=np.float32)
        self._mat_texte = self._tfidf.fit_transform(textes_norm)
        self._artistes_norm = ";" + normaliser_serie(self.df["artists"], garder=";").str.replace(
            r" *; *", ";", regex=True) + ";"
        self._textes_norm = textes_norm.tolist()

        # Index des artistes (au moins 2 morceaux, nom pas trop court,
        # et qui n'est pas un mot de genre ou d'humeur)
        vocab = set(ALIAS_GENRES) | set(self.genres) | {normaliser(m) for ms in MOTS_HUMEUR.values() for m in ms}
        compte = self.df["artists"].str.split(";").explode().value_counts()
        cles = normaliser_serie(pd.Series(compte.index))
        self._artistes = {}
        for (nom, n), cle in zip(compte.items(), cles):
            if n >= 2 and len(cle) >= 3 and cle not in vocab and cle not in MOTS_VIDES:
                self._artistes.setdefault(cle, nom)
        self._liste_artistes = list(self._artistes)
        pop_artiste = (self.df.assign(a=self.df["artists"].str.split(";")).explode("a")
                       .groupby("a")["popularity"].max())
        self._pop_artiste = dict(zip(normaliser_serie(pd.Series(pop_artiste.index)),
                                     pop_artiste.values))
        titres_norm = normaliser_serie(self.df["track_name"])
        self._titres_norm = titres_norm.tolist()
        # Titre « nu », sans (feat. ...) ni - Remastered
        coeur = normaliser_serie(self.df["track_name"].str.split(r" \(| - | \[", n=1,
                                                                  regex=True).str[0])
        self._titres_coeur = coeur.where(coeur != "", titres_norm).tolist()
        self._pop = self.df["popularity"].to_numpy() / 100
        self.df["coeur"] = self._titres_coeur
        self._z = self.df[[f + "_z" for f in FEATURES]].to_numpy()

    def _chercher_titre(self, texte):
        """Meilleur titre couvrant tous les mots du texte -> (indice, popularité) ou None."""
        mots_q = texte.split()
        if not mots_q:
            return None
        s = cosine_similarity(self._tfidf.transform([normaliser(texte)]), self._mat_texte).ravel()
        meilleur = None
        for i in np.argsort(-s)[:300]:
            mots_t = self._titres_norm[i].split()
            if mots_t and all(max(fuzz.ratio(q, t) for t in mots_t) >= 80 for q in mots_q):
                pop = self.df["popularity"].iat[i]
                if meilleur is None or pop > meilleur[1]:
                    meilleur = (i, pop)
        return meilleur

    # -- Analyse de la requête ---------------------------------------------
    def analyser_requete(self, texte):
        req = Requete(texte=texte or "")
        reste = " " + normaliser(texte) + " "
        if not reste.strip():
            return req

        # 0. Décennie : « années 80 », « 80s », « années 2000 », « 1975 »...
        motif = re.search(r"\b(?:annees?|an)\s*(\d{2,4})\b|\b(\d{2,4})\s*'?s\b|\b(19\d{2}|20[0-2]\d)\b",
                          reste)
        if motif:
            n = int(next(g for g in motif.groups() if g))
            if n < 100:
                n += 1900 if n >= 20 else 2000
            if 1920 <= n <= 2029:
                req.decennie = n // 10 * 10
                reste = reste.replace(motif.group(0), " ")
        for mot in (" vieux ", " vieilles ", " retro ", " oldies ", " ancien ", " anciens "):
            if mot in reste and not req.decennie:
                req.decennie = -1           # « vieux » = avant 1980
                reste = reste.replace(mot, " ")

        for expr in ("du moment", "en ce moment", "tendances", "tendance", "actuel", "actuelle",
                     "actuels", "les jeunes", "jeunes", "trending", "hits du moment", "top 50",
                     "nouveautes", "nouveaute", "ca tourne"):
            if f" {expr} " in reste:
                req.tendance = True
                reste = reste.replace(f" {expr} ", " ")

        # 1. Humeurs (expressions les plus longues d'abord)
        mots_h = sorted(((m, h) for h, ms in MOTS_HUMEUR.items() for m in ms),
                        key=lambda x: -len(x[0]))
        for mot, humeur in mots_h:
            mot = normaliser(mot)
            if f" {mot} " in reste:
                req.humeur = req.humeur or humeur
                reste = reste.replace(f" {mot} ", " ")

        # 2. Artistes (avant les genres : « daft punk » n'est pas du punk)
        #    sauf si le texte est en fait un titre plus connu (« unholy », « bohemian rhapsody »)
        mots = [m for m in reste.split() if m not in MOTS_VIDES]
        titre = self._chercher_titre(" ".join(mots))
        trouve = False
        for taille in range(min(4, len(mots)), 0, -1):
            for i in range(len(mots) - taille + 1):
                bout = " ".join(mots[i:i + taille])
                if len(bout) < 4 or bout in MOTS_VIDES:
                    continue
                if bout in self._artistes:
                    cle = bout
                else:
                    seuil = 88 if taille == 1 else 84
                    m = process.extractOne(bout, self._liste_artistes, scorer=fuzz.ratio,
                                           score_cutoff=seuil)
                    cle = m[0] if m else None
                if cle and titre and titre[1] >= self._pop_artiste.get(cle, 0):
                    trouve = True          # c'est un titre : on laisse la recherche de titre
                    break
                if cle:
                    req.artiste = self._artistes[cle]
                    reste = " " + " ".join(mots[:i] + mots[i + taille:]) + " "
                    trouve = True
                    break
            if trouve:
                break

        # 3. Genres : alias puis noms exacts du dataset
        candidats = dict(ALIAS_GENRES)
        for g in self.genres:
            if g not in GENRES_HUMEUR:
                candidats[g] = g
                candidats[g.replace("-", " ")] = g
        for mot in sorted(candidats, key=len, reverse=True):
            if f" {mot} " in reste and candidats[mot] in self.genres:
                if candidats[mot] not in req.genres:
                    req.genres.append(candidats[mot])
                reste = reste.replace(f" {mot} ", " ")

        # 4. Ce qui reste (sans mots vides) = titre
        mots = [m for m in reste.split() if m not in MOTS_VIDES]
        req.texte_libre = " ".join(mots)
        return req

    # -- Scores -------------------------------------------------------------
    def score_genre(self, genres_user):
        if not genres_user:
            return np.full(len(self.df), 0.5)
        genres_user = [g for g in genres_user if g in self.sim_genres.index]
        proximite = self.sim_genres[genres_user].max(axis=1).to_dict()
        return np.array([max(proximite.get(g, 0) for g in gs) for gs in self.df["genres"]])

    def score_humeur(self, humeur):
        if humeur not in PROFILS_HUMEUR:
            return np.full(len(self.df), 0.5)
        profil = PROFILS_HUMEUR[humeur]
        cols = list(profil)
        ecart = self.df[cols].to_numpy() - np.array(list(profil.values()))
        dist = np.sqrt((ecart ** 2).sum(axis=1))
        return 1 - dist / np.sqrt(len(cols))

    def score_recherche(self, texte_libre, artiste=None):
        """Renvoie (score entre 0 et 1, morceau de référence ou None)."""
        n = len(self.df)
        score = np.zeros(n)
        reference = None
        masque_artiste = np.zeros(n, dtype=bool)

        if artiste:
            cle = ";" + normaliser(artiste) + ";"
            masque_artiste = self._artistes_norm.str.contains(cle, regex=False).to_numpy()
            score[masque_artiste] = 0.9 if texte_libre else 1.0

        if texte_libre:
            requete = (texte_libre + " " + (artiste or "")).strip()
            # 1) présélection rapide par TF-IDF  2) reclassement par mots couverts
            s_tfidf = cosine_similarity(self._tfidf.transform([normaliser(requete)]),
                                        self._mat_texte).ravel()
            if artiste:
                s_tfidf = s_tfidf + 0.2 * masque_artiste
            top = np.argsort(-s_tfidf)[:300]
            s_texte = np.zeros(n)
            mots_q = normaliser(requete).split()
            for i in top:
                mots_doc = self._textes_norm[i].split()
                coeur = self._titres_coeur[i].split()
                if not mots_doc or not coeur:
                    continue
                # part des mots tapés retrouvés dans le morceau (fautes tolérées)
                ratios = [max(fuzz.ratio(q, d) for d in mots_doc) for q in mots_q]
                couverture = np.mean([r / 100 if r >= 80 else 0 for r in ratios])
                # part du titre qui correspond à la recherche (favorise « Get Lucky »
                # plutôt que « I Always Get Lucky with You »)
                precision = np.mean([max(fuzz.ratio(c, q) for q in mots_q) >= 80 for c in coeur])
                s_texte[i] = (0.5 * couverture + 0.3 * precision
                              + 0.1 * min(s_tfidf[i], 1) + 0.1 * self._pop[i])
            meilleur = int(np.argmax(s_texte))
            # le meilleur résultat se détache nettement des titres seulement ressemblants
            score = np.maximum(score, 0.85 * s_texte)
            if s_texte[meilleur] >= 0.6:
                reference = self.df.iloc[meilleur]
                score[meilleur] = 1.0

        # Morceaux au son proche (du morceau trouvé, ou du style de l'artiste)
        if reference is not None:
            profil = self._z[reference.name:reference.name + 1]
        elif masque_artiste.any():
            profil = self._z[masque_artiste].mean(axis=0, keepdims=True)
        else:
            return score, None
        s_audio = (cosine_similarity(profil, self._z).ravel() + 1) / 2
        score = np.maximum(score, 0.6 * s_audio)
        if reference is None:
            reference = self.df[masque_artiste].iloc[0]
        return score, reference

    # -- Recommandation -----------------------------------------------------
    def recommander(self, genres=None, humeur=None, requete="", n=12,
                    decouverte=0.3, max_par_artiste=None, aleatoire=0.0, seed=None):
        """
        genres     : genres préférés de l'utilisateur (liste)
        humeur     : clé de PROFILS_HUMEUR (ou None)
        requete    : texte tapé ou dicté
        decouverte : 0 = uniquement ses genres, 1 = ouvert aux genres proches
        aleatoire  : 0 = toujours le même classement, 0.1 = un peu de variété
        Renvoie (DataFrame des morceaux, Requete comprise).
        """
        req = self.analyser_requete(requete)

        # La recherche peut préciser le genre et l'humeur
        genres_eff = req.genres or list(genres or [])
        humeur_eff = req.humeur or humeur

        s_genre = self.score_genre(genres_eff)
        if genres_eff:
            # Moins de découverte = on écrase plus les genres éloignés
            s_genre = np.where(s_genre >= 0.999, 1.0, s_genre * decouverte * 1.4)
        s_humeur = self.score_humeur(humeur_eff)
        s_rech, reference = self.score_recherche(req.texte_libre, req.artiste)
        s_pop = self.df["popularity"].to_numpy() / 100

        # Poids adaptatifs
        if reference is not None:
            w = {"genre": 0.10, "humeur": 0.15, "recherche": 0.70, "pop": 0.05}
        else:
            w = {"genre": 0.50, "humeur": 0.42, "recherche": 0.0, "pop": 0.08}
        if not humeur_eff:          # pas d'humeur : son poids va à la recherche s'il y en a une
            w["recherche" if reference is not None else "genre"] += w["humeur"]; w["humeur"] = 0
        if not genres_eff:
            w["humeur"] += w["genre"]; w["genre"] = 0

        score = (w["genre"] * s_genre + w["humeur"] * s_humeur
                 + w["recherche"] * s_rech + w["pop"] * s_pop)
        if aleatoire:
            rng = np.random.default_rng(seed)
            score = score + rng.normal(0, aleatoire, len(score))

        res = self.df.assign(score=score, s_genre=s_genre, s_humeur=s_humeur,
                             s_recherche=s_rech)
        if req.tendance:
            # morceaux des tops actuels ; à défaut, les morceaux récents et populaires
            masque = res["tendance"] if res["tendance"].any() else \
                (res["year"] >= 2018) & (res["popularity"] >= 60)
            res = res[masque]
        if req.decennie:
            annee = res["year"]
            res = res[annee < 1980] if req.decennie == -1 else \
                res[(annee >= req.decennie) & (annee < req.decennie + 10)]
        res = res.sort_values("score", ascending=False).head(400)
        res = res.drop_duplicates(subset=["coeur", "artists"])   # pas 2 versions du même titre
        # Diversité : pas plus de N morceaux par artiste
        # Variété : nombre max de sons par artiste (None = pas de limite).
        # Quand on cherche un artiste, tous ses sons peuvent s'afficher.
        if max_par_artiste:
            limite = np.where(res["artists"].str.contains(req.artiste or "\x00", regex=False),
                              n, max_par_artiste)
            res = res[res.groupby("artists").cumcount().to_numpy() < limite]
        res = res.head(n)

        res = res.assign(raisons=[self._raisons(r, genres_eff, humeur_eff, reference, req.artiste)
                                  for _, r in res.iterrows()])
        res["match"] = (100 * res["score"] / max(res["score"].max(), 1e-9) * 0.97).round().astype(int)
        return res.reset_index(drop=True), req

    def similaires_a(self, track_ids, n=10, exclure=()):
        """Morceaux au son proche d'un ensemble de morceaux (ex. une playlist)."""
        masque = self.df["track_id"].isin(track_ids).to_numpy()
        if not masque.any():
            return self.df.head(0)
        profil = self._z[masque].mean(axis=0, keepdims=True)
        sim = (cosine_similarity(profil, self._z).ravel() + 1) / 2
        genres = {g for gs in self.df.loc[masque, "genres"] for g in gs}
        bonus = np.array([0.1 if set(gs) & genres else 0 for gs in self.df["genres"]])
        res = self.df.assign(score=sim + bonus + 0.05 * self._pop)
        res = res[~res["track_id"].isin(set(track_ids) | set(exclure))]
        res = res.sort_values("score", ascending=False).drop_duplicates(["coeur", "artists"])
        res = res[res.groupby("artists").cumcount() < 2].head(n)
        res["match"] = (100 * res["score"] / res["score"].max() * 0.97).round().astype(int)
        res["raisons"] = [[("genre", r["genre"]), ("recherche", "Proche de ta playlist")]
                          for _, r in res.iterrows()]
        return res.reset_index(drop=True)

    def retrouver(self, lignes):
        """
        Retrouve dans le catalogue des morceaux venant d'ailleurs (ex. export d'une playlist
        Spotify). lignes : liste de dicts {id, titre, artistes}.
        Correspondance par identifiant Spotify, sinon par titre + premier artiste.
        Renvoie (track_ids trouvés, lignes introuvables).
        """
        if not hasattr(self, "_index_titres"):
            premiers = normaliser_serie(self.df["artists"].str.split(";").str[0])
            self._index_titres = dict(zip(pd.Series(self._titres_coeur) + "|" + premiers,
                                          self.df["track_id"]))
            self._ids = set(self.df["track_id"])
        trouves, manquants = [], []
        for l in lignes:
            tid = str(l.get("id") or "").strip()
            tid = re.split(r"[:/]", tid)[-1].split("?")[0] if tid else ""
            if tid in self._ids:
                trouves.append(tid)
                continue
            titre = normaliser(re.split(r" \(| - | \[", str(l.get("titre", "")))[0])
            artiste = normaliser(re.split(r"[;,]", str(l.get("artistes", "")))[0])
            cle = f"{titre}|{artiste}"
            if cle in self._index_titres:
                trouves.append(self._index_titres[cle])
            else:
                manquants.append(l)
        return list(dict.fromkeys(trouves)), manquants

    def humeur_dominante(self, track_ids):
        """L'humeur dont le profil est le plus proche de la moyenne des morceaux."""
        sous = self.df[self.df["track_id"].isin(track_ids)]
        if sous.empty:
            return None
        moy = sous[["danceability", "energy", "valence", "acousticness", "instrumentalness",
                    "speechiness", "tempo_n", "loudness_n"]].mean()
        distances = {h: np.sqrt(sum((moy[c] - v) ** 2 for c, v in p.items()) / len(p))
                     for h, p in PROFILS_HUMEUR.items()}
        return min(distances, key=distances.get)

    def _raisons(self, r, genres_user, humeur, reference, artiste=None):
        raisons = []
        communs = [g for g in r["genres"] if g in (genres_user or [])]
        if communs:
            raisons.append(("genre", communs[0]))
        elif genres_user:
            proche = max(genres_user, key=lambda g: max(self.sim_genres.loc[x, g] for x in r["genres"]))
            raisons.append(("genre", f"{r['genre']} · proche de {proche}"))
        else:
            raisons.append(("genre", r["genre"]))
        if humeur:
            raisons.append(("humeur", f"{round(100 * r['s_humeur'])}%"))
        if reference is not None and r["s_recherche"] > 0.3:
            if r["s_recherche"] >= 0.95:
                raisons.append(("recherche", "Ta recherche"))
            elif artiste:
                raisons.append(("recherche", f"Style proche de {artiste}"))
            else:
                raisons.append(("recherche", f"Proche de « {reference['track_name'][:30]} »"))
        return raisons
