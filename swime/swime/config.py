"""
Réglages de connexion à la base MySQL de Swime.

Par défaut : WAMP sur ton ordinateur (utilisateur root, sans mot de passe).
La base « swime » et ses tables sont créées automatiquement au premier lancement :
tu n'as rien à faire dans phpMyAdmin.

Si ton MySQL a un mot de passe, ou si WAMP utilise MariaDB sur le port 3307,
modifie les valeurs ci-dessous (ou définis les variables d'environnement SWIME_DB_*).
"""

import os

MYSQL_HOTE = os.getenv("SWIME_DB_HOTE", "localhost")
MYSQL_PORT = int(os.getenv("SWIME_DB_PORT", "3306"))
MYSQL_UTILISATEUR = os.getenv("SWIME_DB_UTILISATEUR", "root")
MYSQL_MOT_DE_PASSE = os.getenv("SWIME_DB_MOT_DE_PASSE", "")
MYSQL_BASE = os.getenv("SWIME_DB_BASE", "swime")
