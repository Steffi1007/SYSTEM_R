"""
Page « Évaluation » : prouve que le moteur Swime recommande mieux que des méthodes simples.

On simule des utilisateurs (un genre + une humeur) et on compare 4 méthodes :
  - Aléatoire       : morceaux tirés au hasard
  - Populaires      : les morceaux les plus populaires du catalogue
  - Genre seul      : les plus populaires du genre de l'utilisateur
  - Swime           : notre moteur (genre + humeur)
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from swime import etat
from swime.moteur import PROFILS_HUMEUR
from swime.theme import styliser_figure, titre_section

moteur = etat.moteur()
N = 10

titre_section("Évaluation du", "moteur")
st.markdown(
    "On simule des utilisateurs (un genre et une humeur) et on compare Swime à trois méthodes "
    "simples, sur quatre critères :\n"
    "- **Précision genre** : part des morceaux recommandés qui sont dans le genre demandé\n"
    "- **Respect de l'humeur** : proximité moyenne avec le profil audio de l'humeur (0 à 1)\n"
    "- **Diversité** : part d'artistes différents dans la liste\n"
    "- **Nouveauté** : à quel point on sort des tubes (1 − popularité moyenne)")

# -- Les données ------------------------------------------------------------------
with st.expander(icon=":material/database:", label=f"Les données : {len(moteur.df):,} morceaux · {len(moteur.genres)} genres "
                 f"· {len(moteur.rapport)} fichiers".replace(",", " "), expanded=False):
    st.caption("Swime reconnaît chaque fichier par ses colonnes, les met au même format, "
               "retrouve les genres manquants grâce aux artistes, puis supprime les doublons.")
    if moteur.rapport:
        st.dataframe(pd.DataFrame(moteur.rapport).rename(columns={
            "fichier": "Fichier", "type": "Type", "lignes": "Lignes", "utilisees": "Utilisées",
            "detail": "Ce qui a été fait"}), hide_index=True, width="stretch")
    annees = moteur.df["year"].dropna()
    if annees.empty:
        st.caption("Années de sortie : non renseignées dans les fichiers du catalogue.")
    else:
        part_annees = len(annees) / len(moteur.df) if len(moteur.df) else 0
        st.caption(f"Années couvertes : {int(annees.min())} à {int(annees.max())} "
                   f"({part_annees:.0%} des morceaux ont une année connue).")

nb = st.slider("Nombre d'utilisateurs simulés", 20, 200, 60, 20)


@st.cache_data(show_spinner="Évaluation en cours...")
def evaluer(nb_utilisateurs):
    rng = np.random.default_rng(42)
    df = moteur.df
    genres = rng.choice(moteur.genres, nb_utilisateurs)
    humeurs = rng.choice(list(PROFILS_HUMEUR), nb_utilisateurs)
    lignes = []
    for genre, humeur in zip(genres, humeurs):
        s_humeur = pd.Series(moteur.score_humeur(humeur), index=df.index)
        du_genre = df[df["genres"].map(lambda gs: genre in gs)]
        methodes = {
            "Aléatoire": df.sample(N, random_state=int(rng.integers(1e6))),
            "Populaires": df.nlargest(N, "popularity"),
            "Genre seul": du_genre.nlargest(N, "popularity"),
            "Swime": moteur.recommander(genres=[genre], humeur=humeur, n=N, decouverte=0.3)[0],
        }
        for nom, res in methodes.items():
            idx = df.index[df["track_id"].isin(res["track_id"])]
            lignes.append({
                "Méthode": nom,
                "Précision genre": res["genres"].map(lambda gs: genre in gs).mean(),
                "Respect de l'humeur": s_humeur.loc[idx].mean(),
                "Diversité": res["artists"].nunique() / len(res),
                "Nouveauté": 1 - res["popularity"].mean() / 100,
            })
    return pd.DataFrame(lignes).groupby("Méthode").mean().loc[
        ["Aléatoire", "Populaires", "Genre seul", "Swime"]]


if st.button("Lancer l'évaluation", type="primary") or "eval_faite" in st.session_state:
    st.session_state.eval_faite = True
    resultats = evaluer(nb)
    st.dataframe(resultats.style.format("{:.0%}", subset=["Précision genre", "Diversité",
                                                          "Nouveauté"])
                 .format("{:.2f}", subset=["Respect de l'humeur"])
                 .highlight_max(color="#FF2E8855"), width="stretch")
    long = resultats.reset_index().melt(id_vars="Méthode", var_name="Critère", value_name="Score")
    fig = px.bar(long, x="Critère", y="Score", color="Méthode", barmode="group",
                 color_discrete_map={"Aléatoire": "#5A5A85", "Populaires": "#00E5FF",
                                     "Genre seul": "#8B5CF6", "Swime": "#FF2E88"})
    fig.update_layout(xaxis_title=None, yaxis_title=None, legend_title=None)
    st.plotly_chart(styliser_figure(fig, 420), width="stretch")
    precision = resultats.loc["Swime", "Précision genre"]
    humeur_swime = resultats.loc["Swime", "Respect de l'humeur"]
    humeur_genre = resultats.loc["Genre seul", "Respect de l'humeur"]
    st.success(f"Swime garde {precision:.0%} de précision sur le genre tout en respectant "
               f"mieux l'humeur ({humeur_swime:.2f} contre {humeur_genre:.2f} pour "
               f"« Genre seul »).")
