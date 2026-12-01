"""Page « Mon Wrapped » : le bilan musical de l'utilisateur."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from swime import etat
from swime.theme import HUMEURS, PALETTE, chiffre, couleur_humeur, icones_html, styliser_figure, titre_section

e = st.session_state
moteur = etat.moteur()

from swime import donnees
ids = list(etat.aimes())
for p in etat.playlists():
    ids += donnees.morceaux_playlist(etat.db(), etat.uid(), p["id"])
ids = list(dict.fromkeys(ids))
titre_section("Ton Swime", "Wrapped")

if len(ids) < 3:
    st.info("Aime ou ajoute au moins 3 morceaux à tes playlists pour découvrir ton Wrapped.")
    st.stop()

df = etat.morceaux(ids)
genres = df["genres"].explode().value_counts()
artistes = df["artists"].str.split(";").explode().value_counts()
humeur = moteur.humeur_dominante(ids)
accent = couleur_humeur(humeur)

# Grande révélation
st.markdown(f"""
<div class="sw-carte" style="text-align:center;padding:28px">
  <div style="color:var(--sw-doux)">Ton humeur musicale</div>
  <div style="font-family:\'Space Grotesk\',sans-serif;font-size:3rem;font-weight:700;color:{accent};
       text-shadow:0 0 24px {accent}">{icones_html(HUMEURS[humeur]['label'])}</div>
  <div style="color:var(--sw-doux)">Ton genre n°1 : <b style="color:var(--sw-texte)">
       {genres.index[0]}</b> · Ton artiste n°1 : <b style="color:var(--sw-texte)">
       {artistes.index[0]}</b></div>
</div>""", unsafe_allow_html=True)

k = st.columns(4)
for col, (label, val) in zip(k, [("Morceaux", len(df)),
                                 ("Minutes", round(df["duration_ms"].sum() / 60000)),
                                 ("Artistes", len(artistes)), ("Genres", len(genres))]):
    with col:
        chiffre(label, val)

c1, c2 = st.columns(2)
with c1:
    st.markdown("**Tes genres**")
    top = genres.head(8).sort_values()
    fig = px.bar(x=top.values, y=top.index, orientation="h")
    fig.update_traces(marker_color=accent)
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    st.plotly_chart(styliser_figure(fig, 340), width="stretch")
with c2:
    st.markdown("**Ton profil sonore**")
    labels = {"danceability": "Dansant", "energy": "Énergie", "valence": "Joie",
              "acousticness": "Acoustique", "instrumentalness": "Instrumental",
              "speechiness": "Paroles"}
    moy = df[list(labels)].mean()
    radar = go.Figure(go.Scatterpolar(r=list(moy.values) + [moy.values[0]],
                                      theta=list(labels.values()) + ["Dansant"],
                                      fill="toself", line_color=accent))
    radar.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                   radialaxis=dict(range=[0, 1], showticklabels=False)))
    st.plotly_chart(styliser_figure(radar, 340), width="stretch")

st.markdown("**Tes artistes du moment**")
st.markdown("".join(f'<span class="sw-badge humeur">{a}</span>' for a in artistes.head(10).index),
            unsafe_allow_html=True)
