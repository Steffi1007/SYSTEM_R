"""Tests de la fusion des datasets.  Lancer : py -m pytest tests/"""
import pytest

from swime.sources import associer_genres, detecter_type, lire_liste


@pytest.mark.parametrize("colonnes, attendu", [
    (["track_id", "track_name", "artists", "track_genre", "energy"], "morceaux_genre"),
    (["id", "name", "artists", "year", "energy"], "morceaux"),
    (["genres", "artists", "count", "energy"], "genres_artistes"),
    (["year", "x"], None),
])
def test_detection_des_fichiers(colonnes, attendu):
    assert detecter_type(colonnes) == attendu


def test_lecture_des_listes():
    assert lire_liste("['Daft Punk', 'Pharrell Williams']") == ["Daft Punk", "Pharrell Williams"]
    assert lire_liste("[]") == []
    assert lire_liste("Queen") == ["Queen"]


@pytest.mark.parametrize("fin, attendus", [
    ("french hip hop", {"french", "hip-hop"}),
    ("dance pop", {"dance", "pop"}),
    ("gangster rap", {"hip-hop"}),
    ("adult standards", {"jazz"}),
    ("classic rock", {"rock"}),
    ("k-pop", {"k-pop"}),
    ("new wave", {"synth-pop"}),
    ("regional mexican", {"latin"}),
])
def test_genres_precis_vers_genres_swime(fin, attendus):
    association, _ = associer_genres([fin])
    assert attendus <= set(association[fin])


def _faux_top_spotify(chemin):
    """Petit fichier au format « Top Spotify Songs in 73 Countries » (Kaggle)."""
    import pandas as pd
    audio = dict(danceability=0.7, energy=0.6, key=1, loudness=-6.0, mode=1, speechiness=0.3,
                 acousticness=0.1, instrumentalness=0.0, liveness=0.1, valence=0.5,
                 tempo=110.0, time_signature=4)
    lignes = []
    for jour in ["2025-03-01", "2025-03-02"]:
        for rang, (tid, nom, art, pays) in enumerate([
                ("id_dadju", "Jaloux", "Dadju", "FR"),
                ("id_gims", "Ciel", "GIMS", "FR"),
                ("id_duo", "Bolide allemand", "SDM, Ninho", "FR"),
                ("id_bad", "DtMF", "Bad Bunny", "MX")], start=1):
            lignes.append(dict(spotify_id=tid, name=nom, artists=art, daily_rank=rang,
                               daily_movement=0, weekly_movement=0, country=pays,
                               snapshot_date=jour, popularity=90, is_explicit=False,
                               duration_ms=180000, album_name="Album",
                               album_release_date="2024-10-01", **audio))
    pd.DataFrame(lignes).to_csv(chemin, index=False)


def test_tops_spotify(tmp_path):
    from swime.sources import _charger_tendances, detecter_type
    import pandas as pd
    f = tmp_path / "universal_top_spotify_songs.csv"
    _faux_top_spotify(f)
    assert detecter_type(pd.read_csv(f, nrows=0).columns) == "tendances"
    deja = [pd.DataFrame({"artists": ["Bad Bunny"], "track_genre": ["reggaeton"]})]
    df, detail = _charger_tendances(f, deja)
    assert detail["morceaux"] == 4                      # une ligne par morceau, pas par jour
    assert df["tendance"].all()
    duo = df[df["track_id"] == "id_duo"]
    assert duo["artists"].iloc[0] == "SDM;Ninho"        # format d'artistes de Swime
    assert "french" in set(duo["track_genre"])          # artiste inconnu -> genre du pays (FR)
    assert set(df[df["track_id"] == "id_bad"]["track_genre"]) == {"reggaeton"}  # artiste connu
    assert df["year"].iloc[0] == 2024
