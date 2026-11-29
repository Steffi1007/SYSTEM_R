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

# Adresse publique de Swime, utilisée dans les liens de partage et les QR codes.
# - Vide (par défaut) : Swime utilise l'adresse de ton PC sur le Wi-Fi (ex. http://192.168.1.20:8501),
#   le QR code marche alors pour les téléphones connectés au même Wi-Fi.
# - Une fois Swime en ligne (ou avec un tunnel), mets ici son adresse, ex. "https://swime.streamlit.app"
URL_PUBLIQUE = os.getenv("SWIME_URL_PUBLIQUE", "")
