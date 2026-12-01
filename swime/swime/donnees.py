"""
Stockage des données utilisateurs de Swime (comptes, profils, playlists, j'aime, partages).

Base MySQL (celle de WAMP) : la base « swime » et ses tables sont créées automatiquement
au premier lancement. Réglages de connexion : swime/config.py.
(Les tests utilisent une petite base SQLite temporaire, avec exactement le même code.)
- Les mots de passe ne sont JAMAIS stockés en clair : hachage PBKDF2-SHA256 + sel aléatoire.
- Chaque fonction qui lit ou modifie une playlist vérifie qu'elle appartient à l'utilisateur
  (ou qu'elle lui a été partagée) : un utilisateur ne voit jamais les données d'un autre.
- Une playlist est privée par défaut. Le partage se fait par pseudo (à un ami précis)
  ou par lien public (jeton secret), désactivable à tout moment.

Pour la mise en ligne, il suffit de pointer swime/config.py vers une base MySQL en ligne.
"""

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime

from swime import config

ITERATIONS = 200_000

SCHEMA_MYSQL = [
    """CREATE TABLE IF NOT EXISTS utilisateurs (
        id       INT AUTO_INCREMENT PRIMARY KEY,
        pseudo   VARCHAR(20) NOT NULL UNIQUE,
        hash     CHAR(64) NOT NULL,
        sel      CHAR(32) NOT NULL,
        profil   TEXT NOT NULL,
        cree_le  DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS playlists (
        id              INT AUTO_INCREMENT PRIMARY KEY,
        utilisateur_id  INT NOT NULL,
        nom             VARCHAR(60) NOT NULL,
        jeton_public    VARCHAR(32) NULL UNIQUE,
        cree_le         DATETIME NOT NULL,
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS playlist_morceaux (
        playlist_id INT NOT NULL,
        track_id    VARCHAR(32) NOT NULL,
        position    INT NOT NULL,
        PRIMARY KEY (playlist_id, track_id),
        FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS aimes (
        utilisateur_id INT NOT NULL,
        track_id       VARCHAR(32) NOT NULL,
        PRIMARY KEY (utilisateur_id, track_id),
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS partages (
        playlist_id     INT NOT NULL,
        destinataire_id INT NOT NULL,
        partage_le      DATETIME NOT NULL,
        PRIMARY KEY (playlist_id, destinataire_id),
        FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
        FOREIGN KEY (destinataire_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS ecoutes (
        id              INT AUTO_INCREMENT PRIMARY KEY,
        utilisateur_id  INT NOT NULL,
        track_id        VARCHAR(32) NOT NULL,
        ecoute_le       DATETIME NOT NULL,
        INDEX (utilisateur_id, id),
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    pseudo      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    hash        TEXT NOT NULL,
    sel         TEXT NOT NULL,
    profil      TEXT NOT NULL,
    cree_le     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playlists (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur_id  INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    nom             TEXT NOT NULL,
    jeton_public    TEXT UNIQUE,
    cree_le         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playlist_morceaux (
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    track_id    TEXT NOT NULL,
    position    INTEGER NOT NULL,
    PRIMARY KEY (playlist_id, track_id)
);
CREATE TABLE IF NOT EXISTS aimes (
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    track_id       TEXT NOT NULL,
    PRIMARY KEY (utilisateur_id, track_id)
);
CREATE TABLE IF NOT EXISTS partages (
    playlist_id     INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    destinataire_id INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    partage_le      TEXT NOT NULL,
    PRIMARY KEY (playlist_id, destinataire_id)
);
CREATE TABLE IF NOT EXISTS ecoutes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    track_id       TEXT NOT NULL,
    ecoute_le      TEXT NOT NULL
);
"""


class ErreurSwime(Exception):
    """Erreur à afficher telle quelle à l'utilisateur."""


def _maintenant():
    return datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


class Base:
    """
    Petite couche commune à MySQL et SQLite.
    Les requêtes sont écrites avec des « ? » ; elles sont adaptées pour MySQL (« %s »).
    Un verrou évite que deux utilisateurs connectés en même temps se marchent dessus.
    """

    def __init__(self, con, mysql, ouvrir=None):
        self.con = con
        self.mysql = mysql
        self._ouvrir = ouvrir                # pour rouvrir la connexion si MySQL l'a coupée
        self._verrou = threading.RLock()

    def _verifier_connexion(self):
        try:
            self.con.ping()
        except Exception:
            self.con = self._ouvrir()

    def _sql(self, requete):
        if self.mysql:
            requete = requete.replace("?", "%s").replace("INSERT OR IGNORE", "INSERT IGNORE")
        return requete

    def execute(self, requete, params=()):
        with self._verrou:
            if self.mysql:
                self._verifier_connexion()           # MySQL coupe les connexions inactives
                cur = self.con.cursor()
                cur.execute(self._sql(requete), params)
                return cur
            return self.con.execute(requete, params)

    def executemany(self, requete, lignes):
        with self._verrou:
            if self.mysql:
                cur = self.con.cursor()
                cur.executemany(self._sql(requete), list(lignes))
                return cur
            return self.con.executemany(requete, lignes)

    @contextmanager
    def transaction(self):
        """Tout ou rien : si une étape échoue, rien n'est enregistré."""
        with self._verrou:
            if self.mysql:
                self._verifier_connexion()
                self.con.begin()
            else:
                self.con.execute("BEGIN")
            try:
                yield self
                self.con.commit()
            except Exception:
                self.con.rollback()
                raise


def connexion(chemin_sqlite=None):
    """
    Sans argument : base MySQL réglée dans swime/config.py (créée si besoin).
    Avec un chemin : base SQLite (utilisé par les tests).
    """
    if chemin_sqlite is not None:
        con = sqlite3.connect(chemin_sqlite, check_same_thread=False, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(SCHEMA_SQLITE)
        return Base(con, mysql=False)

    import pymysql

    def ouvrir(base=None):
        return pymysql.connect(host=config.MYSQL_HOTE, port=config.MYSQL_PORT,
                               user=config.MYSQL_UTILISATEUR, password=config.MYSQL_MOT_DE_PASSE,
                               database=base, charset="utf8mb4",
                               cursorclass=pymysql.cursors.DictCursor,
                               autocommit=True, connect_timeout=5)

    try:
        con = ouvrir()
    except pymysql.err.OperationalError as err:
        raise ErreurSwime(
            f"Impossible de se connecter à MySQL ({config.MYSQL_HOTE}:{config.MYSQL_PORT}). "
            "Vérifie que WAMP est lancé (icône verte) et les réglages de swime/config.py. "
            f"Détail : {err.args[-1]}") from err
    with con.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_BASE}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    con.select_db(config.MYSQL_BASE)
    with con.cursor() as cur:
        for table in SCHEMA_MYSQL:
            cur.execute(table)
    nom_base = config.MYSQL_BASE
    return Base(con, mysql=True, ouvrir=lambda: ouvrir(nom_base))


# ---------------------------------------------------------------------------
# Comptes
# ---------------------------------------------------------------------------
def _hacher(mot_de_passe, sel):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), bytes.fromhex(sel),
                               ITERATIONS).hex()


def creer_compte(con, pseudo, mot_de_passe):
    pseudo = (pseudo or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,20}", pseudo):
        raise ErreurSwime("Le pseudo doit faire 3 à 20 caractères : lettres, chiffres, _ . -")
    if len(mot_de_passe or "") < 8:
        raise ErreurSwime("Le mot de passe doit faire au moins 8 caractères.")
    if con.execute("SELECT 1 FROM utilisateurs WHERE pseudo = ?", (pseudo,)).fetchone():
        raise ErreurSwime("Ce pseudo est déjà pris.")
    sel = secrets.token_hex(16)
    with con.transaction():
        cur = con.execute(
            "INSERT INTO utilisateurs (pseudo, hash, sel, profil, cree_le) VALUES (?, ?, ?, ?, ?)",
            (pseudo, _hacher(mot_de_passe, sel), sel, "{}", _maintenant()))
        uid = cur.lastrowid
        con.execute("INSERT INTO playlists (utilisateur_id, nom, cree_le) VALUES (?, ?, ?)",
                    (uid, "Ma première playlist", _maintenant()))
    return uid


def verifier_connexion(con, pseudo, mot_de_passe):
    """Renvoie l'id de l'utilisateur, ou lève ErreurSwime (même message dans tous les cas,
    pour ne pas révéler si un pseudo existe)."""
    ligne = con.execute("SELECT id, hash, sel FROM utilisateurs WHERE pseudo = ?",
                        ((pseudo or "").strip(),)).fetchone()
    if ligne is None:
        _hacher(mot_de_passe or "", secrets.token_hex(16))   # même temps de réponse
        raise ErreurSwime("Pseudo ou mot de passe incorrect.")
    if not hmac.compare_digest(_hacher(mot_de_passe or "", ligne["sel"]), ligne["hash"]):
        raise ErreurSwime("Pseudo ou mot de passe incorrect.")
    return ligne["id"]


def changer_mot_de_passe(con, uid, ancien, nouveau):
    pseudo = pseudo_de(con, uid)
    verifier_connexion(con, pseudo, ancien)
    if len(nouveau or "") < 8:
        raise ErreurSwime("Le nouveau mot de passe doit faire au moins 8 caractères.")
    sel = secrets.token_hex(16)
    with con.transaction():
        con.execute("UPDATE utilisateurs SET hash = ?, sel = ? WHERE id = ?",
                    (_hacher(nouveau, sel), sel, uid))


def supprimer_compte(con, uid, mot_de_passe):
    verifier_connexion(con, pseudo_de(con, uid), mot_de_passe)
    with con.transaction():
        con.execute("DELETE FROM utilisateurs WHERE id = ?", (uid,))


def pseudo_de(con, uid):
    ligne = con.execute("SELECT pseudo FROM utilisateurs WHERE id = ?", (uid,)).fetchone()
    return ligne["pseudo"] if ligne else None


def lire_profil(con, uid):
    ligne = con.execute("SELECT profil FROM utilisateurs WHERE id = ?", (uid,)).fetchone()
    return json.loads(ligne["profil"]) if ligne else {}


def enregistrer_profil(con, uid, profil):
    with con.transaction():
        con.execute("UPDATE utilisateurs SET profil = ? WHERE id = ?",
                    (json.dumps(profil, ensure_ascii=False), uid))


def exporter_donnees(con, uid):
    """Toutes les données d'un utilisateur (droit d'accès RGPD), sans le mot de passe."""
    u = con.execute("SELECT pseudo, cree_le, profil FROM utilisateurs WHERE id = ?",
                    (uid,)).fetchone()
    return {
        "pseudo": u["pseudo"], "compte_cree_le": str(u["cree_le"]),
        "profil": json.loads(u["profil"]),
        "aimes": aimes(con, uid),
        "ecoutes_recentes": ecoutes_recentes(con, uid, GARDER_ECOUTES),
        "playlists": [{"nom": p["nom"], "morceaux": morceaux_playlist(con, uid, p["id"]),
                       "lien_public_actif": bool(p["jeton_public"])}
                      for p in mes_playlists(con, uid)],
    }


# ---------------------------------------------------------------------------
# J'aime
# ---------------------------------------------------------------------------
def aimes(con, uid):
    return [r["track_id"] for r in
            con.execute("SELECT track_id FROM aimes WHERE utilisateur_id = ?", (uid,))]


def basculer_aime(con, uid, track_id):
    with con.transaction():
        if con.execute("DELETE FROM aimes WHERE utilisateur_id = ? AND track_id = ?",
                       (uid, track_id)).rowcount == 0:
            con.execute("INSERT INTO aimes VALUES (?, ?)", (uid, track_id))


# ---------------------------------------------------------------------------
# Écoutes (historique « Écoutés récemment »)
# ---------------------------------------------------------------------------
GARDER_ECOUTES = 50      # on ne garde que les 50 dernières écoutes de chaque utilisateur


def enregistrer_ecoute(con, uid, track_id):
    with con.transaction():
        con.execute("INSERT INTO ecoutes (utilisateur_id, track_id, ecoute_le) VALUES (?, ?, ?)",
                    (uid, track_id, _maintenant()))
        con.execute("DELETE FROM ecoutes WHERE utilisateur_id = ? AND id NOT IN ("
                    "SELECT id FROM (SELECT id FROM ecoutes WHERE utilisateur_id = ? "
                    "ORDER BY id DESC LIMIT ?) AS recentes)", (uid, uid, GARDER_ECOUTES))


def ecoutes_recentes(con, uid, n=10):
    """Les derniers sons écoutés, du plus récent au plus ancien, sans doublon."""
    return [r["track_id"] for r in con.execute(
        "SELECT track_id, MAX(id) AS dernier FROM ecoutes WHERE utilisateur_id = ? "
        "GROUP BY track_id ORDER BY dernier DESC LIMIT ?", (uid, int(n)))]


# ---------------------------------------------------------------------------
# Playlists (toujours filtrées par propriétaire)
# ---------------------------------------------------------------------------
def mes_playlists(con, uid):
    return [dict(r) for r in con.execute(
        "SELECT id, nom, jeton_public FROM playlists WHERE utilisateur_id = ? "
        "ORDER BY id", (uid,))]


def _verifier_proprietaire(con, uid, playlist_id):
    if not con.execute("SELECT 1 FROM playlists WHERE id = ? AND utilisateur_id = ?",
                       (playlist_id, uid)).fetchone():
        raise ErreurSwime("Cette playlist n'existe pas ou ne t'appartient pas.")


def creer_playlist(con, uid, nom, track_ids=()):
    nom = (nom or "").strip()[:60]
    if not nom:
        raise ErreurSwime("Donne un nom à ta playlist.")
    with con.transaction():
        pid = con.execute("INSERT INTO playlists (utilisateur_id, nom, cree_le) "
                          "VALUES (?, ?, ?)", (uid, nom, _maintenant())).lastrowid
        con.executemany("INSERT OR IGNORE INTO playlist_morceaux VALUES (?, ?, ?)",
                        [(pid, t, i) for i, t in enumerate(track_ids)])
    return pid


def renommer_playlist(con, uid, playlist_id, nom):
    _verifier_proprietaire(con, uid, playlist_id)
    nom = (nom or "").strip()[:60]
    if not nom:
        raise ErreurSwime("Le nom ne peut pas être vide.")
    with con.transaction():
        con.execute("UPDATE playlists SET nom = ? WHERE id = ?", (nom, playlist_id))


def supprimer_playlist(con, uid, playlist_id):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        con.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))


def morceaux_playlist(con, uid, playlist_id):
    """Morceaux d'une playlist que l'utilisateur possède OU qu'on lui a partagée."""
    autorise = con.execute(
        "SELECT 1 FROM playlists p LEFT JOIN partages s ON s.playlist_id = p.id "
        "WHERE p.id = ? AND (p.utilisateur_id = ? OR s.destinataire_id = ?)",
        (playlist_id, uid, uid)).fetchone()
    if not autorise:
        raise ErreurSwime("Tu n'as pas accès à cette playlist.")
    return [r["track_id"] for r in con.execute(
        "SELECT track_id FROM playlist_morceaux WHERE playlist_id = ? ORDER BY position",
        (playlist_id,))]


def ajouter_morceau(con, uid, playlist_id, track_id):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        pos = con.execute("SELECT COALESCE(MAX(position), -1) + 1 AS pos FROM playlist_morceaux "
                          "WHERE playlist_id = ?", (playlist_id,)).fetchone()["pos"]
        con.execute("INSERT OR IGNORE INTO playlist_morceaux VALUES (?, ?, ?)",
                    (playlist_id, track_id, pos))


def retirer_morceau(con, uid, playlist_id, track_id):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        con.execute("DELETE FROM playlist_morceaux WHERE playlist_id = ? AND track_id = ?",
                    (playlist_id, track_id))


def remplacer_morceaux(con, uid, playlist_id, track_ids):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        con.execute("DELETE FROM playlist_morceaux WHERE playlist_id = ?", (playlist_id,))
        con.executemany("INSERT OR IGNORE INTO playlist_morceaux VALUES (?, ?, ?)",
                        [(playlist_id, t, i) for i, t in enumerate(track_ids)])


# ---------------------------------------------------------------------------
# Partage
# ---------------------------------------------------------------------------
def partager_avec(con, uid, playlist_id, pseudo_ami):
    _verifier_proprietaire(con, uid, playlist_id)
    ami = con.execute("SELECT id FROM utilisateurs WHERE pseudo = ?",
                      ((pseudo_ami or "").strip(),)).fetchone()
    if ami is None:
        raise ErreurSwime(f"Aucun utilisateur ne s'appelle « {pseudo_ami} ».")
    if ami["id"] == uid:
        raise ErreurSwime("Tu ne peux pas te partager une playlist à toi-même.")
    with con.transaction():
        con.execute("INSERT OR IGNORE INTO partages VALUES (?, ?, ?)",
                    (playlist_id, ami["id"], _maintenant()))


def retirer_partage(con, uid, playlist_id, pseudo_ami):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        con.execute("DELETE FROM partages WHERE playlist_id = ? AND destinataire_id = "
                    "(SELECT id FROM utilisateurs WHERE pseudo = ?)", (playlist_id, pseudo_ami))


def destinataires(con, uid, playlist_id):
    _verifier_proprietaire(con, uid, playlist_id)
    return [r["pseudo"] for r in con.execute(
        "SELECT u.pseudo FROM partages s JOIN utilisateurs u ON u.id = s.destinataire_id "
        "WHERE s.playlist_id = ? ORDER BY u.pseudo", (playlist_id,))]


def partagees_avec_moi(con, uid):
    return [dict(r) for r in con.execute(
        "SELECT p.id, p.nom, u.pseudo AS de, s.partage_le FROM partages s "
        "JOIN playlists p ON p.id = s.playlist_id JOIN utilisateurs u ON u.id = p.utilisateur_id "
        "WHERE s.destinataire_id = ? ORDER BY s.partage_le DESC", (uid,))]


def activer_lien_public(con, uid, playlist_id):
    _verifier_proprietaire(con, uid, playlist_id)
    jeton = secrets.token_urlsafe(12)
    with con.transaction():
        con.execute("UPDATE playlists SET jeton_public = ? WHERE id = ?", (jeton, playlist_id))
    return jeton


def desactiver_lien_public(con, uid, playlist_id):
    _verifier_proprietaire(con, uid, playlist_id)
    with con.transaction():
        con.execute("UPDATE playlists SET jeton_public = NULL WHERE id = ?", (playlist_id,))


def playlist_publique(con, jeton):
    """Playlist ouverte par lien public : (nom, pseudo du créateur, track_ids) ou None."""
    if not jeton:
        return None
    p = con.execute("SELECT p.id, p.nom, u.pseudo FROM playlists p JOIN utilisateurs u "
                    "ON u.id = p.utilisateur_id WHERE p.jeton_public = ?", (jeton,)).fetchone()
    if p is None:
        return None
    ids = [r["track_id"] for r in con.execute(
        "SELECT track_id FROM playlist_morceaux WHERE playlist_id = ? ORDER BY position",
        (p["id"],))]
    return p["nom"], p["pseudo"], ids
