"""
Thème visuel de Swime — « Neon night ».

- PALETTE : couleurs fixes de l'application
- HUMEURS : couleur d'accent qui change selon l'humeur choisie
- appliquer_theme(humeur) : injecte le CSS dans la page Streamlit
- carte_morceau(...) : HTML d'une carte de morceau
"""

import streamlit as st
from swime.sources import infos_streams_spotify

PALETTE = {
    "fond": "#0B0B1A",        # fond nuit
    "carte": "#16162E",       # cartes, barre latérale
    "carte_hover": "#1F1F3D",
    "bordure": "#2A2A4A",
    "texte": "#F5F5FF",       # texte principal (blanc cassé, jamais de néon)
    "texte_doux": "#9A9AC0",  # texte secondaire
    "rose": "#FF2E88",        # accent principal
    "cyan": "#00E5FF",        # accent secondaire
    "violet": "#8B5CF6",      # accent tertiaire
}

# Couleur d'accent de l'interface selon l'humeur de l'utilisateur
HUMEURS = {
    "fete":          {"label": "🎉 Fête",          "couleur": "#FF2E88"},
    "joyeux":        {"label": "😊 Joyeux",        "couleur": "#FFD23F"},
    "energique":     {"label": "⚡ Énergique",     "couleur": "#FF8A00"},
    "calme":         {"label": "😌 Calme",         "couleur": "#00E5FF"},
    "concentration": {"label": "📚 Concentration", "couleur": "#8B5CF6"},
    "triste":        {"label": "😢 Triste",        "couleur": "#4D7CFE"},
    "romantique":    {"label": "❤️ Romantique",    "couleur": "#FF6FB5"},
    "enerve":        {"label": "😠 Énervé",        "couleur": "#FF3B3B"},
}


def couleur_humeur(humeur):
    return HUMEURS.get(humeur, {"couleur": PALETTE["rose"]})["couleur"]


def appliquer_theme(humeur=None):
    """À appeler en haut de chaque page, après st.set_page_config."""
    p = PALETTE
    accent = couleur_humeur(humeur)
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&display=swap');

:root {{
  --sw-accent: {accent};
  --sw-cyan: {p['cyan']};
  --sw-violet: {p['violet']};
  --sw-fond: {p['fond']};
  --sw-carte: {p['carte']};
  --sw-bordure: {p['bordure']};
  --sw-texte: {p['texte']};
  --sw-doux: {p['texte_doux']};
}}

/* Fond général + police */
.stApp {{
  background:
    radial-gradient(900px 500px at 85% -10%, color-mix(in srgb, var(--sw-accent) 18%, transparent), transparent 70%),
    radial-gradient(700px 400px at -10% 110%, color-mix(in srgb, var(--sw-violet) 14%, transparent), transparent 70%),
    var(--sw-fond);
  transition: background 0.6s ease;
}}
html, body, [class*="css"], .stMarkdown, p, label, input, textarea {{
  font-family: 'Inter', sans-serif;
}}
h1, h2, h3, .sw-logo {{
  font-family: 'Space Grotesk', sans-serif !important;
  letter-spacing: -0.02em;
}}

/* Logo */
.sw-logo {{
  font-size: 3rem !important; font-weight: 700; margin: 0; line-height: 1.1;
  color: var(--sw-accent);
  text-shadow: 0 0 18px color-mix(in srgb, var(--sw-accent) 70%, transparent);
  transition: color 0.6s ease, text-shadow 0.6s ease;
}}
.sw-slogan {{ color: var(--sw-doux); margin: 0 0 1.2rem; font-size: 1.05rem; }}

/* Barre latérale */
[data-testid="stSidebar"] {{
  background: color-mix(in srgb, var(--sw-carte) 92%, transparent);
  border-right: 1px solid var(--sw-bordure);
}}

/* Champs de saisie */
.stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div {{
  background: var(--sw-carte) !important;
  border: 1px solid var(--sw-bordure) !important;
  border-radius: 12px !important;
  color: var(--sw-texte) !important;
}}
.stTextInput input:focus {{
  border-color: var(--sw-accent) !important;
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--sw-accent) 30%, transparent) !important;
}}

/* Boutons */
.stButton > button, .stDownloadButton > button {{
  background: transparent;
  border: 1px solid var(--sw-accent);
  color: var(--sw-accent);
  border-radius: 999px;
  font-weight: 600;
  transition: all 0.2s ease;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
  background: var(--sw-accent);
  color: var(--sw-fond);
  box-shadow: 0 0 20px color-mix(in srgb, var(--sw-accent) 60%, transparent);
  border-color: var(--sw-accent);
}}
.stButton > button[kind="primary"] {{
  background: var(--sw-accent); color: var(--sw-fond); border: none;
}}

/* Puces d'humeur (st.pills) */
[data-testid="stButtonGroup"] button[aria-checked="true"] {{
  background: color-mix(in srgb, var(--sw-accent) 20%, transparent) !important;
  border-color: var(--sw-accent) !important;
  color: var(--sw-accent) !important;
  box-shadow: 0 0 14px color-mix(in srgb, var(--sw-accent) 45%, transparent);
}}
[data-testid="stButtonGroup"] button:hover {{ border-color: var(--sw-accent) !important; }}

/* Lecteur Spotify */
iframe[src*="spotify"] {{ border-radius: 12px; }}

/* Puces (multiselect) */
[data-testid="stMultiSelect"] span[data-baseweb="tag"], [data-baseweb="tag"] {{
  background: color-mix(in srgb, var(--sw-accent) 22%, transparent) !important;
  border: 1px solid var(--sw-accent) !important;
  border-radius: 999px !important;
}}

/* Curseurs */
[data-testid="stSlider"] [role="slider"] {{
  background: var(--sw-accent) !important;
  box-shadow: 0 0 12px var(--sw-accent);
}}

/* Cartes de morceaux */
.sw-carte {{
  background: var(--sw-carte);
  border: 1px solid var(--sw-bordure);
  border-radius: 16px;
  padding: 14px 16px 10px;
  margin-bottom: 4px;
  transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}}
.sw-carte:hover {{
  transform: translateY(-3px);
  border-color: var(--sw-accent);
  box-shadow: 0 8px 30px color-mix(in srgb, var(--sw-accent) 25%, transparent);
}}
.sw-titre {{ color: var(--sw-texte); font-weight: 600; font-size: 1.02rem; margin: 0; }}
.sw-artiste {{ color: var(--sw-doux); font-size: 0.88rem; margin: 2px 0 8px; }}
.sw-badge {{
  display: inline-block; font-size: 0.75rem; padding: 2px 10px; margin: 0 6px 6px 0;
  border-radius: 999px; border: 1px solid var(--sw-bordure); color: var(--sw-texte);
}}
.sw-badge.genre {{ border-color: var(--sw-cyan); color: var(--sw-cyan); }}
.sw-badge.humeur {{ border-color: var(--sw-accent); color: var(--sw-accent); }}
.sw-badge.recherche {{ border-color: var(--sw-violet); color: #B79CFF; }}
.sw-badge.match {{ background: var(--sw-accent); color: var(--sw-fond); border: none; font-weight: 600; }}

/* Titres de section */
.sw-section {{
  font-family: 'Space Grotesk', sans-serif; font-size: 1.6rem !important; font-weight: 700;
  margin: 1.2rem 0 0.6rem; color: var(--sw-texte);
}}
.sw-section span {{ color: var(--sw-accent); }}

/* Masque le menu et le pied de page Streamlit pour un rendu « produit » */
#MainMenu, footer {{ visibility: hidden; }}
</style>
""", unsafe_allow_html=True)


def logo(slogan="La musique qui suit ton humeur"):
    st.markdown(f'<div class="sw-logo">Swime</div><div class="sw-slogan">{slogan}</div>',
                unsafe_allow_html=True)


def titre_section(texte, mot_accent=""):
    st.markdown(f'<p class="sw-section">{texte} <span>{mot_accent}</span></p>',
                unsafe_allow_html=True)


def carte_morceau(titre, artistes, raisons=(), match=None, annee=None):
    """
    HTML d'une carte de morceau. Le lecteur Spotify s'affiche en dessous.
    raisons : liste de (type, texte) venant du moteur, type = genre | humeur | recherche
    """
    icones = {"genre": "🎸", "humeur": "", "recherche": "🔍"}
    streams, source_streams = infos_streams_spotify(titre, artistes)
    artistes = artistes.replace(";", ", ")
    if annee and annee == annee:          # annee == annee : écarte les NaN
        artistes += f" · {int(annee)}"
    badges = "".join(f'<span class="sw-badge {t}">{icones.get(t, "")} {txt}</span>'
                     for t, txt in raisons)
    if match is not None:
        badges += f'<span class="sw-badge match">{match}% match</span>'
    if streams is not None:
        nombre = f"{streams:,}".replace(",", " ")
        precision = ("données 2024" if source_streams == "2024"
                     else "Top 10 000 · date et périmètre non confirmés")
        badges += (f'<span class="sw-badge" style="border-color:#1DB954;color:#1DB954">'
                   f'🎧 {nombre} écoutes Spotify · {precision}</span>')
    else:
        badges += ('<span class="sw-badge" style="color:var(--sw-doux)">'
                   'Écoutes Spotify : non disponibles</span>')
    return (f'<div class="sw-carte"><p class="sw-titre">{titre}</p>'
            f'<p class="sw-artiste">{artistes}</p>{badges}</div>')


def compris(elements):
    """Bandeau « J'ai compris : ... » sous la barre de recherche."""
    if not elements:
        return
    puces = "".join(f'<span class="sw-badge humeur">{e}</span>' for e in elements)
    st.markdown(f'<div style="margin:-6px 0 4px"><span style="color:var(--sw-doux);'
                f'font-size:0.85rem;margin-right:8px">J\'ai compris :</span>{puces}</div>',
                unsafe_allow_html=True)


def styliser_figure(fig, hauteur=420):
    """Applique le style Neon night à un graphique Plotly."""
    fig.update_layout(
        template="plotly_dark", height=hauteur,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=PALETTE["texte"]),
        margin=dict(l=10, r=10, t=30, b=10),
        colorway=[PALETTE["rose"], PALETTE["cyan"], PALETTE["violet"], "#FF8A00", "#FFD23F"],
    )
    return fig


def chiffre(label, valeur):
    """Petite tuile de statistique."""
    st.markdown(f'<div class="sw-carte" style="text-align:center"><div style="color:var(--sw-doux);'
                f'font-size:0.85rem">{label}</div><div style="font-family:\'Space Grotesk\',sans-serif;'
                f'font-size:2rem;font-weight:700;color:var(--sw-accent)">{valeur}</div></div>',
                unsafe_allow_html=True)
