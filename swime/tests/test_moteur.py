"""Tests du moteur Swime.  Lancer : python -m pytest tests/"""
import pytest
from swime.moteur import MoteurSwime


@pytest.fixture(scope="module")
def moteur():
    return MoteurSwime("data/spotify-tracks-dataset-detailed.csv")


@pytest.mark.parametrize("texte, genres, humeur", [
    ("rap pour le sport", ["hip-hop"], "energique"),
    ("mets moi du kpop joyeux", ["k-pop"], "joyeux"),
    ("musique pour mes révisions", [], "concentration"),
    ("un truc chill", [], "calme"),
    ("rock pour la pluie", ["rock"], "triste"),
])
def test_analyse_genre_humeur(moteur, texte, genres, humeur):
    req = moteur.analyser_requete(texte)
    assert req.genres == genres
    assert req.humeur == humeur


@pytest.mark.parametrize("texte, artiste", [
    ("daft punk", "Daft Punk"),       # pas le genre « punk »
    ("dafr punk", "Daft Punk"),       # faute de frappe
    ("eminem", "Eminem"),
    ("stromae pour la pluie", "Stromae"),
])
def test_detection_artiste(moteur, texte, artiste):
    assert moteur.analyser_requete(texte).artiste == artiste


@pytest.mark.parametrize("texte, titre", [
    ("unholy", "Unholy"),
    ("bohemian rapsody", "Bohemian Rhapsody"),   # faute de frappe
    ("get lucky", "Get Lucky"),
    ("blinding lights", "Blinding Lights"),
])
def test_recherche_titre_en_premier(moteur, texte, titre):
    res, _ = moteur.recommander(["rock"], None, texte, n=5)
    assert res.iloc[0]["track_name"].startswith(titre)


def test_humeur_triste_donne_des_morceaux_tristes(moteur):
    res, _ = moteur.recommander(["pop"], "triste", "", n=20)
    assert res["valence"].mean() < 0.35


def test_humeur_energique_donne_des_morceaux_energiques(moteur):
    res, _ = moteur.recommander(["pop"], "energique", "", n=20)
    assert res["energy"].mean() > 0.8


def test_genre_respecte_sans_decouverte(moteur):
    res, _ = moteur.recommander(["jazz"], "calme", "", n=20, decouverte=0)
    assert all("jazz" in g for g in res["genres"])


def test_diversite_artistes(moteur):
    res, _ = moteur.recommander(["pop"], "fete", "", n=12, max_par_artiste=2)
    assert res["artists"].value_counts().max() <= 2
