"""Page « Explorer les genres » : carte des 114 genres + fiche détaillée d'un genre."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.decomposition import PCA

from swime import etat
from swime.theme import PALETTE, couleur_humeur, styliser_figure, titre_section

e = st.session_state
moteur = etat.moteur()
accent = couleur_humeur(e.humeur)

titre_section("Explorer les", "genres")
st.caption("Survole un point pour voir le genre. Chaque point est un genre. Plus deux genres sont proches, plus leur son se ressemble "
           "(énergie, tempo, acoustique, voix...).")


@st.cache_data
def carte_genres():
    profils = moteur.profils_genres_z
    coords = PCA(n_components=2, random_state=0).fit_transform(profils)
    bruts = moteur.profils_genres
    return pd.DataFrame({"genre": profils.index, "x": coords[:, 0], "y": coords[:, 1],
                         "energie": bruts["energy"].values,
                         "joie": bruts["valence"].values})


carte = carte_genres()
carte["type"] = carte["genre"].map(lambda g: "Tes genres" if g in e.genres else "Autres genres")

genre = st.selectbox("Choisis un genre", moteur.genres,
                     index=moteur.genres.index(e.genres[0]) if e.genres else 0)
carte.loc[carte["genre"] == genre, "type"] = "Genre choisi"

carte["etiquette"] = carte["genre"].where(carte["type"] != "Autres genres", "")
fig = px.scatter(carte, x="x", y="y", text="etiquette", color="type", hover_name="genre",
                 color_discrete_map={"Genre choisi": accent, "Tes genres": PALETTE["cyan"],
                                     "Autres genres": "#5A5A85"},
                 hover_data={"x": False, "y": False, "energie": ":.2f", "joie": ":.2f"})
fig.update_traces(textposition="top center", marker=dict(size=11), textfont_size=13)
fig.update_xaxes(visible=False)
fig.update_yaxes(visible=False)
st.plotly_chart(styliser_figure(fig, 560).update_layout(legend_title=None), width="stretch")

# -- Fiche du genre -----------------------------------------------------------
titre_section("Zoom sur", genre)
c1, c2 = st.columns([1, 1])

with c1:
    labels = {"danceability": "Dansant", "energy": "Énergie", "valence": "Joie",
              "acousticness": "Acoustique", "instrumentalness": "Instrumental",
              "speechiness": "Paroles", "liveness": "Live", "tempo_n": "Tempo"}
    profil = moteur.profils_genres.loc[genre]
    moyenne = moteur.profils_genres.mean()
    radar = go.Figure()
    for nom, valeurs, couleur in [("Moyenne", moyenne, "#5A5A85"), (genre, profil, accent)]:
        radar.add_trace(go.Scatterpolar(r=list(valeurs.values) + [valeurs.values[0]],
                                        theta=list(labels.values()) + [labels["danceability"]],
                                        fill="toself", name=nom, line_color=couleur,
                                        opacity=0.85))
    radar.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                   radialaxis=dict(range=[0, 1], showticklabels=False)))
    st.plotly_chart(styliser_figure(radar, 380), width="stretch")

with c2:
    st.markdown("**Genres les plus proches**")
    proches = moteur.sim_genres[genre].drop(genre).sort_values(ascending=False).head(6)
    st.markdown("".join(f'<span class="sw-badge genre">{g} · {round(100 * s)}%</span>'
                        for g, s in proches.items()), unsafe_allow_html=True)
    st.markdown("**Artistes phares**")
    artistes = (moteur.df[moteur.df["genres"].map(lambda gs: genre in gs)]
                .assign(a=lambda d: d["artists"].str.split(";")).explode("a")
                .groupby("a")["popularity"].sum().sort_values(ascending=False).head(8))
    st.markdown("".join(f'<span class="sw-badge humeur">{a}</span>' for a in artistes.index),
                unsafe_allow_html=True)
    def ajouter_genre(g=genre):
        e.genres = e.genres + [g]

    st.button(f"Ajouter {genre} à mes genres", icon=":material/add:", disabled=genre in e.genres,
              on_click=ajouter_genre)

titre_section("Incontournables en", genre)
res, _ = moteur.recommander(genres=[genre], humeur=None, n=6, decouverte=0,
                            max_par_artiste=etat.max_par_artiste())
etat.grille(res, prefixe="ex")

# -- 100 ans de musique (data_by_year) ------------------------------------------
if moteur.annees is not None:
    titre_section("100 ans de", "musique")
    st.caption("Comment le son a évolué de 1921 à 2020 (moyenne des morceaux de chaque année).")
    criteres = {"energy": "Énergie", "danceability": "Dansant", "valence": "Joie",
                "acousticness": "Acoustique", "speechiness": "Paroles"}
    choisis = st.multiselect("Caractéristiques", list(criteres), default=["energy", "acousticness",
                             "danceability"], format_func=criteres.get)
    if choisis:
        evolution = moteur.annees.melt(id_vars="year", value_vars=choisis,
                                       var_name="Caractéristique", value_name="Valeur")
        evolution["Caractéristique"] = evolution["Caractéristique"].map(criteres)
        fig = px.line(evolution, x="year", y="Valeur", color="Caractéristique")
        fig.update_layout(xaxis_title=None, yaxis_title=None, legend_title=None)
        st.plotly_chart(styliser_figure(fig, 380), width="stretch")
    decennie = st.select_slider("Écouter une décennie", options=list(range(1920, 2030, 10)),
                                value=1980, format_func=lambda d: f"Années {d}")
    res, _ = moteur.recommander(genres=e.genres, humeur=e.humeur, requete=f"annees {decennie}",
                                n=6, decouverte=0.6, max_par_artiste=etat.max_par_artiste())
    etat.grille(res, humeur=e.humeur, prefixe="dec")
