"""Tests des comptes, de la confidentialité et du partage.  Lancer : py -m pytest tests/"""
import pytest

from swime import donnees as d
from swime.donnees import ErreurSwime


def _mysql_disponible():
    try:
        d.connexion()
        return True
    except Exception:
        return False


# Chaque test tourne sur SQLite, et aussi sur MySQL si WAMP est lancé
# (dans une base de test séparée « swime_test », vidée à chaque test).
@pytest.fixture(params=["sqlite", "mysql"])
def con(request, tmp_path, monkeypatch):
    if request.param == "sqlite":
        return d.connexion(tmp_path / "test.db")
    from swime import config
    monkeypatch.setattr(config, "MYSQL_BASE", "swime_test")
    if not _mysql_disponible():
        pytest.skip("MySQL non lancé")
    base = d.connexion()
    for table in ["partages", "aimes", "playlist_morceaux", "playlists", "utilisateurs"]:
        base.execute(f"DELETE FROM {table}")
    return base


def test_creation_et_connexion(con):
    uid = d.creer_compte(con, "lina", "motdepasse1")
    assert d.verifier_connexion(con, "lina", "motdepasse1") == uid
    assert d.verifier_connexion(con, "LINA", "motdepasse1") == uid   # pseudo sans casse


def test_mot_de_passe_jamais_en_clair(con):
    d.creer_compte(con, "lina", "motdepasse1")
    ligne = con.execute("SELECT * FROM utilisateurs").fetchone()
    assert "motdepasse1" not in str(dict(ligne))


@pytest.mark.parametrize("pseudo, mdp", [("li", "motdepasse1"), ("lina!", "motdepasse1"),
                                         ("lina", "court")])
def test_inscription_refusee(con, pseudo, mdp):
    with pytest.raises(ErreurSwime):
        d.creer_compte(con, pseudo, mdp)


def test_pseudo_unique(con):
    d.creer_compte(con, "lina", "motdepasse1")
    with pytest.raises(ErreurSwime, match="déjà pris"):
        d.creer_compte(con, "Lina", "autremotdepasse")


def test_mauvais_mot_de_passe_meme_message(con):
    d.creer_compte(con, "lina", "motdepasse1")
    with pytest.raises(ErreurSwime) as e1:
        d.verifier_connexion(con, "lina", "faux")
    with pytest.raises(ErreurSwime) as e2:
        d.verifier_connexion(con, "inconnu", "faux")
    assert str(e1.value) == str(e2.value)   # ne révèle pas si le pseudo existe


def test_donnees_privees(con):
    a = d.creer_compte(con, "lina", "motdepasse1")
    b = d.creer_compte(con, "tom", "motdepasse2")
    pid = d.creer_playlist(con, a, "Secret", ["t1", "t2"])
    d.basculer_aime(con, a, "t1")
    assert d.mes_playlists(con, b) == [p for p in d.mes_playlists(con, b) if p["nom"] != "Secret"]
    assert d.aimes(con, b) == []
    with pytest.raises(ErreurSwime):
        d.morceaux_playlist(con, b, pid)        # tom ne peut pas lire
    with pytest.raises(ErreurSwime):
        d.ajouter_morceau(con, b, pid, "t9")    # ni modifier
    with pytest.raises(ErreurSwime):
        d.supprimer_playlist(con, b, pid)       # ni supprimer


def test_partage_par_pseudo(con):
    a = d.creer_compte(con, "lina", "motdepasse1")
    b = d.creer_compte(con, "tom", "motdepasse2")
    pid = d.creer_playlist(con, a, "Soirée", ["t1", "t2"])
    d.partager_avec(con, a, pid, "tom")
    assert d.partagees_avec_moi(con, b)[0]["nom"] == "Soirée"
    assert d.morceaux_playlist(con, b, pid) == ["t1", "t2"]   # tom peut lire
    with pytest.raises(ErreurSwime):
        d.ajouter_morceau(con, b, pid, "t9")                  # mais pas modifier
    d.retirer_partage(con, a, pid, "tom")
    assert d.partagees_avec_moi(con, b) == []


def test_lien_public(con):
    a = d.creer_compte(con, "lina", "motdepasse1")
    pid = d.creer_playlist(con, a, "Road trip", ["t1"])
    assert d.playlist_publique(con, "nimportequoi") is None
    jeton = d.activer_lien_public(con, a, pid)
    assert d.playlist_publique(con, jeton) == ("Road trip", "lina", ["t1"])
    d.desactiver_lien_public(con, a, pid)
    assert d.playlist_publique(con, jeton) is None


def test_profil_et_suppression_compte(con):
    a = d.creer_compte(con, "lina", "motdepasse1")
    d.enregistrer_profil(con, a, {"genres": ["jazz"], "humeur": "calme"})
    assert d.lire_profil(con, a)["genres"] == ["jazz"]
    d.creer_playlist(con, a, "X", ["t1"])
    with pytest.raises(ErreurSwime):
        d.supprimer_compte(con, a, "mauvais")
    d.supprimer_compte(con, a, "motdepasse1")
    assert con.execute("SELECT COUNT(*) AS n FROM playlists").fetchone()["n"] == 0   # tout effacé


def test_changer_mot_de_passe(con):
    a = d.creer_compte(con, "lina", "motdepasse1")
    d.changer_mot_de_passe(con, a, "motdepasse1", "nouveaumdp9")
    assert d.verifier_connexion(con, "lina", "nouveaumdp9") == a
    with pytest.raises(ErreurSwime):
        d.verifier_connexion(con, "lina", "motdepasse1")
