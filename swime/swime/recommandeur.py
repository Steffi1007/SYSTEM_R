"""
Système de recommandation de musique basé sur le genre.

Fonctionnalités :
  1. Recommander des morceaux d'un genre donné (populaires, avec un peu de variété)
  2. Trouver les genres les plus proches d'un genre (profil audio moyen)
  3. Partir d'un morceau : recommander des morceaux du même genre au son similaire

Usage :
    python recommandeur_genre.py chemin/vers/dataset.csv
"""

import sys
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity

FEATURES = [
    "danceability", "energy", "loudness", "speechiness", "acousticness",
    "instrumentalness", "liveness", "valence", "tempo",
]


# ---------------------------------------------------------------------------
# Chargement et nettoyage
# ---------------------------------------------------------------------------
def charger_donnees(chemin):
    df = pd.read_csv(chemin)
    df = df.drop(columns=[c for c in df.columns if c.startswith("Unnamed")])
    df = df.dropna(subset=["track_name", "artists"])

    # Un même morceau peut apparaître dans plusieurs genres :
    # on garde une ligne par (morceau, genre) mais on supprime les doublons exacts
    df = df.drop_duplicates(subset=["track_id", "track_genre"])
    # Même titre + même artiste sur plusieurs albums -> on garde le plus populaire
    df = (df.sort_values("popularity", ascending=False)
            .drop_duplicates(subset=["track_name", "artists", "track_genre"]))

    # Normalisation des caractéristiques audio (échelles très différentes)
    scaler = StandardScaler()
    df[[f + "_norm" for f in FEATURES]] = scaler.fit_transform(df[FEATURES])
    return df.reset_index(drop=True)


class RecommandeurGenre:
    def __init__(self, df):
        self.df = df
        self.cols_norm = [f + "_norm" for f in FEATURES]
        self.genres = sorted(df["track_genre"].unique())
        # Profil audio moyen de chaque genre
        self.profils = df.groupby("track_genre")[self.cols_norm].mean()
        self.sim_genres = pd.DataFrame(
            cosine_similarity(self.profils),
            index=self.profils.index, columns=self.profils.index,
        )

    # -- utilitaires --------------------------------------------------------
    def trouver_genre(self, saisie):
        saisie = saisie.strip().lower()
        if saisie in self.genres:
            return saisie
        candidats = [g for g in self.genres if saisie in g]
        return candidats[0] if len(candidats) == 1 else None

    def suggestions_genre(self, saisie):
        saisie = saisie.strip().lower()
        return [g for g in self.genres if saisie[:3] in g][:10]

    # -- 1. Recommandation par genre ----------------------------------------
    def recommander_par_genre(self, genre, n=10, popularite_min=30, seed=None):
        """Tire n morceaux du genre, pondérés par la popularité (variété + qualité)."""
        sous = self.df[(self.df["track_genre"] == genre)
                       & (self.df["popularity"] >= popularite_min)]
        if sous.empty:
            sous = self.df[self.df["track_genre"] == genre]
        sous = sous.drop_duplicates(subset=["track_id"])
        poids = sous["popularity"] + 1
        n = min(n, len(sous))
        choix = sous.sample(n=n, weights=poids, random_state=seed)
        return choix.sort_values("popularity", ascending=False)[
            ["track_name", "artists", "popularity"]]

    # -- 2. Genres proches --------------------------------------------------
    def genres_proches(self, genre, n=5):
        s = self.sim_genres[genre].drop(genre).sort_values(ascending=False)
        return s.head(n).round(3)

    def recommander_multi_genres(self, genre, n=10, n_genres=3, seed=None):
        """Mélange le genre choisi avec ses genres les plus proches."""
        genres = [genre] + list(self.genres_proches(genre, n_genres).index)
        parts = []
        par_genre = max(1, n // len(genres))
        for g in genres:
            r = self.recommander_par_genre(g, par_genre, seed=seed)
            r = r.assign(genre=g)
            parts.append(r)
        res = pd.concat(parts).drop_duplicates(subset=["track_name", "artists"])
        return res.head(n)

    # -- 3. À partir d'un morceau -------------------------------------------
    def chercher_morceau(self, titre):
        masque = self.df["track_name"].str.lower().str.contains(
            titre.strip().lower(), regex=False)
        return (self.df[masque].drop_duplicates(subset=["track_id"])
                .sort_values("popularity", ascending=False))

    def recommander_par_morceau(self, track_id, n=10):
        """Morceaux du même genre dont le profil audio est le plus proche."""
        lignes = self.df[self.df["track_id"] == track_id]
        ref = lignes.iloc[0]
        genres = lignes["track_genre"].unique()
        candidats = self.df[self.df["track_genre"].isin(genres)
                            & (self.df["track_id"] != track_id)
                            & (self.df["track_name"] != ref["track_name"])]
        candidats = candidats.drop_duplicates(subset=["track_id"])
        sim = cosine_similarity(ref[self.cols_norm].values.reshape(1, -1).astype(float),
                                candidats[self.cols_norm].values)[0]
        candidats = candidats.assign(similarite=sim.round(3))
        return (candidats.sort_values("similarite", ascending=False)
                .drop_duplicates(subset=["track_name", "artists"])
                .head(n)[["track_name", "artists", "track_genre", "similarite"]])


# ---------------------------------------------------------------------------
# Interface en ligne de commande
# ---------------------------------------------------------------------------
def afficher(df):
    print(df.to_string(index=False) if not df.empty else "  (aucun résultat)")


def demander_genre(reco):
    while True:
        saisie = input("Genre (ou 'liste' pour tout voir) : ")
        if saisie.strip().lower() == "liste":
            print(", ".join(reco.genres))
            continue
        g = reco.trouver_genre(saisie)
        if g:
            return g
        print("Genre introuvable. Suggestions :", reco.suggestions_genre(saisie))


def main():
    chemin = sys.argv[1] if len(sys.argv) > 1 else "spotify-tracks-dataset-detailed.csv"
    print("Chargement des données...")
    reco = RecommandeurGenre(charger_donnees(chemin))
    print(f"{len(reco.df)} morceaux, {len(reco.genres)} genres chargés.\n")

    while True:
        print("\n=== MENU ===")
        print("1. Recommander des morceaux d'un genre")
        print("2. Voir les genres proches d'un genre")
        print("3. Découvrir : mon genre + genres proches")
        print("4. Partir d'un morceau que j'aime")
        print("0. Quitter")
        choix = input("> ").strip()

        if choix == "1":
            g = demander_genre(reco)
            print(f"\n>> Recommandations en {g} :")
            afficher(reco.recommander_par_genre(g))
        elif choix == "2":
            g = demander_genre(reco)
            print(f"\nGenres les plus proches de {g} (similarité) :")
            print(reco.genres_proches(g).to_string())
        elif choix == "3":
            g = demander_genre(reco)
            print(f"\n>> Découverte autour de {g} :")
            afficher(reco.recommander_multi_genres(g))
        elif choix == "4":
            res = reco.chercher_morceau(input("Titre du morceau : "))
            if res.empty:
                print("Morceau introuvable.")
                continue
            top = res.head(5).reset_index(drop=True)
            for i, r in top.iterrows():
                print(f"  {i + 1}. {r['track_name']} — {r['artists']} ({r['track_genre']})")
            try:
                idx = int(input("Numéro : ")) - 1
                tid = top.loc[idx, "track_id"]
            except (ValueError, KeyError):
                print("Choix invalide.")
                continue
            print("\n>> Morceaux similaires :")
            afficher(reco.recommander_par_morceau(tid))
        elif choix == "0":
            break


if __name__ == "__main__":
    main()
