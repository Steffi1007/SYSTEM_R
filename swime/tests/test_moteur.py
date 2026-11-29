"""Tests du moteur Swime.  Lancer : python -m pytest tests/"""
import pytest
from swime.moteur import MoteurSwime


@pytest.fixture(scope="module")
def moteur():
    from swime.sources import construire_catalogue
    morceaux, extras, rapport = construire_catalogue("data")
    return MoteurSwime(morceaux, extras["par_annee"], rapport)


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


def test_original_avant_les_reprises(moteur):
    res, _ = moteur.recommander(["pop"], None, "bohemian rapsody", n=3)
    assert res.iloc[0]["artists"] == "Queen"


@pytest.mark.parametrize("texte, decennie", [
    ("années 80", 1980), ("rock des années 70", 1970), ("hits 2000s", 2000), ("vieux jazz", -1),
])
def test_decennie(moteur, texte, decennie):
    req = moteur.analyser_requete(texte)
    assert req.decennie == decennie
    res, _ = moteur.recommander([], None, texte, n=10)
    if decennie == -1:
        assert (res["year"] < 1980).all()
    else:
        assert res["year"].between(decennie, decennie + 9).all()


def test_catalogue_fusionne(moteur):
    assert len(moteur.df) > 200_000                     # bien plus que le dataset d'origine
    assert moteur.df["track_id"].is_unique
    assert moteur.df["genres"].map(len).min() >= 1     # tout morceau a au moins un genre
