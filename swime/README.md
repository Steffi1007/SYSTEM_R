# Swime 🎧

La musique qui suit ton humeur : des recommandations selon **ton genre**, **ton humeur** et **ce que tu tapes ou dis**.

## Lancer

Prérequis : **WAMP lancé** (icône verte). La base MySQL `swime` et ses tables sont créées
automatiquement au premier lancement. Réglages (utilisateur, mot de passe, port) : `swime/config.py`.

Windows (dans le dossier qui contient `app.py`) :
```
py -m pip install -r requirements.txt
py -m streamlit run app.py
```
Mac / Linux : remplacer `py` par `python3`.

## Données

Swime fusionne automatiquement tous les CSV de `data/` et `data/sources/` :

```
data/
├── spotify-tracks-dataset-detailed.csv   (114 000 lignes, 114 genres)
└── sources/
    ├── data.csv              (170 653 morceaux 1921-2020, sans genre)
    ├── data_w_genres.csv     (genres de 28 680 artistes)
    ├── data_by_genres.csv    (profils audio de 2 973 genres précis)
    ├── data_by_year.csv      (moyennes par année)
    └── data_by_artist.csv    (moyennes par artiste, non utilisé)
```

**Musique actuelle (recommandé)** : ajouter dans `data/sources/` le fichier du dataset Kaggle
« Top Spotify Songs in 73 Countries (Daily Updated) » (`universal_top_spotify_songs.csv`).
Ses morceaux sont marqués « tendance » : recherche « rap du moment », « ce que les jeunes
écoutent », « tendances »... Les morceaux sans caractéristiques audio sont ignorés.

Chaque fichier est reconnu par ses colonnes (le nom n'a pas d'importance). Les morceaux de
`data.csv` récupèrent les genres de leurs artistes ; les ~3 000 genres précis sont ramenés aux
114 genres de Swime (par le nom, par des règles, ou par le profil audio le plus proche).
Les doublons sont supprimés en gardant tous les genres et l'année.
Résultat : **~213 000 morceaux** (contre ~81 000 avec le seul dataset d'origine).

Le résultat est mis en cache (`data/.cache_swime_*.pkl`) : 1er lancement 1 à 3 min,
ensuite quelques secondes. Le cache est refait si un fichier change.

Tests : `py -m pytest tests/` (les tests des comptes tournent sur SQLite, et aussi sur MySQL si WAMP est lancé, dans une base séparée `swime_test`)

## Pages

| Page | Contenu |
|---|---|
| 🎧 Pour toi | Recommandations genre + humeur + recherche (texte ou voix) |
| 🌌 Explorer les genres | Carte des 114 genres, profil radar, genres proches, artistes phares |
| 🎶 Mes playlists | Plusieurs playlists, génération auto (humeur + durée + consigne), import d'une playlist Spotify (CSV Exportify), suggestions, partage, export CSV |
| ✨ Mon Wrapped | Bilan : humeur musicale, genres, profil sonore, artistes |
| 📊 Évaluation | Swime comparé à 3 méthodes simples sur 4 critères |
| 👤 Mon compte | Changer le mot de passe, télécharger ses données, supprimer son compte |
| 🔐 Connexion | Connexion et création de compte |
| 📩 Playlist partagée | S'ouvre quand on clique sur un lien public (visible même sans compte) |

## Comptes et confidentialité

- Chaque utilisateur a son compte (pseudo + mot de passe). Profil, playlists et « j'aime » sont enregistrés dans la base **MySQL `swime`** (visible dans phpMyAdmin) et retrouvés à chaque connexion.
- Tables : `utilisateurs`, `playlists`, `playlist_morceaux`, `aimes`, `partages` (clés étrangères avec suppression en cascade).
- Mots de passe hachés (PBKDF2-SHA256, 200 000 itérations, sel aléatoire) : jamais stockés en clair.
- Message d'erreur identique pour un pseudo inconnu et un mauvais mot de passe (on ne révèle pas quels pseudos existent).
- Chaque accès à une playlist vérifie qu'elle appartient à l'utilisateur (ou qu'elle lui a été partagée).
- Playlists privées par défaut. Partage : à un ami par son pseudo (lecture seule, révocable) ou par lien public (jeton secret, désactivable).
- RGPD : export de toutes ses données en JSON et suppression définitive du compte.

## Structure

| Fichier | Rôle |
|---|---|
| `swime/moteur.py` | Moteur de recommandation : score genre + humeur + recherche |
| `swime/sources.py` | Fusion des datasets (détection, genres, doublons) |
| `swime/theme.py` | Thème Neon night : palette, couleurs par humeur, CSS, cartes |
| `swime/vocal.py` | Commande vocale (Whisper, en local) |
| `swime/recommandeur.py` | Première version en ligne de commande (référence) |
| `swime/donnees.py` | Comptes, playlists, j'aime, partages (base MySQL) |
| `swime/config.py` | Réglages de connexion MySQL |
| `swime/etat.py` | Utilisateur connecté, playlist active, cartes de morceaux |
| `app.py` | Navigation + profil commun (barre latérale) |
| `pages/` | Une page = un fichier |
| `tests/test_moteur.py` | Tests automatiques du moteur |

## Comment marche le moteur

`score = w_genre × genre + w_humeur × humeur + w_recherche × recherche + w_pop × popularité`

- **Genre** : 1 si le morceau est dans tes genres, sinon similarité audio entre genres (curseur « Découverte »).
- **Humeur** : distance entre le morceau et le profil audio de l'humeur (énergie, valence, tempo...).
- **Recherche** : la phrase est analysée → humeur (« sport », « révisions », « pluie »...), artiste (même avec une faute), genre (« rap » → hip-hop), décennie (« années 80 », « vieux »), titre.
- Les poids s'adaptent : une recherche d'artiste ou de titre passe au premier plan.
- Variété : nombre de sons par artiste réglable dans le profil (1 à illimité) ; quand on cherche un artiste, tous ses sons s'affichent. Jamais deux versions du même titre.

## Limites actuelles

- Recharger la page (F5) déconnecte : il faut se reconnecter (les données, elles, sont gardées).
- La base MySQL de WAMP est sur ton ordinateur : chaque PC du groupe a ses propres comptes. Pour la mise en ligne, il suffit de mettre l'adresse d'une base MySQL en ligne dans `swime/config.py`.
- Le lien public ne marche pour les amis qu'une fois l'appli en ligne.
