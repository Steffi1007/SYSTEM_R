"""
Thème visuel de Swime — « Neon night ».

- PALETTE : couleurs fixes de l'application
- HUMEURS : couleur d'accent qui change selon l'humeur choisie
- appliquer_theme(humeur) : injecte le CSS dans la page Streamlit
- carte_morceau(...) : HTML d'une carte de morceau
"""

import re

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
    "fete":          {"icone": "celebration",                      "nom": "Fête",          "couleur": "#FF2E88"},
    "joyeux":        {"icone": "sentiment_very_satisfied",         "nom": "Joyeux",        "couleur": "#FFD23F"},
    "energique":     {"icone": "bolt",                             "nom": "Énergique",     "couleur": "#FF8A00"},
    "calme":         {"icone": "spa",                              "nom": "Calme",         "couleur": "#00E5FF"},
    "concentration": {"icone": "menu_book",                        "nom": "Concentration", "couleur": "#8B5CF6"},
    "triste":        {"icone": "rainy",                            "nom": "Triste",        "couleur": "#4D7CFE"},
    "romantique":    {"icone": "favorite",                         "nom": "Romantique",    "couleur": "#FF6FB5"},
    "enerve":        {"icone": "sentiment_extremely_dissatisfied", "nom": "Énervé",        "couleur": "#FF3B3B"},
}
# « label » = icône + nom, au format des icônes Material de Streamlit (:material/nom:).
# Streamlit l'affiche tel quel dans ses widgets ; nos blocs HTML le convertissent (icones_html).
for _h in HUMEURS.values():
    _h["label"] = f":material/{_h['icone']}: {_h['nom']}"

_MOTIF_ICONE = re.compile(r":material/([a-z0-9_]+):")


def icone(nom):
    """Icône Material en HTML, pour nos propres blocs (cartes, titres, badges)."""
    return f'<span class="sw-ic" aria-hidden="true">{nom}</span>'


def icones_html(texte):
    """Remplace les :material/nom: d'un texte par de vraies icônes HTML."""
    return _MOTIF_ICONE.sub(lambda m: icone(m.group(1)), str(texte))


# ---------- Motifs musicaux (dessinés en SVG, aucune image à télécharger) ----------
from urllib.parse import quote as _quote

def _svg_url(svg):
    return 'url("data:image/svg+xml,' + _quote(svg) + '")'

# Forme d'onde : barres de hauteurs variées, utilisée comme masque (la couleur vient du dégradé)
_HAUTEURS = [6, 11, 17, 9, 22, 14, 7, 19, 24, 12, 8, 16, 21, 10, 5, 13, 20, 15, 9, 18]
_ONDE = _svg_url(
    "<svg xmlns='http://www.w3.org/2000/svg' width='120' height='24' viewBox='0 0 120 24'>"
    + "".join(f"<rect x='{i * 6 + 1}' y='{(24 - h) / 2}' width='3' height='{h}' rx='1.5'/>"
              for i, h in enumerate(_HAUTEURS))
    + "</svg>")

# Fond : notes de musique très discrètes, sur une portée
_NOTE = ("<g transform='translate({x} {y}) rotate({r})'>"
         "<ellipse cx='6' cy='22' rx='6' ry='4.3' transform='rotate(-20 6 22)'/>"
         "<rect x='10.6' y='0' width='1.8' height='22'/>"
         "<path d='M12.4 0 C17 3 21 6 18 13 C18 8 15 6 12.4 6Z'/></g>")
_NOTES = _svg_url(
    "<svg xmlns='http://www.w3.org/2000/svg' width='360' height='360' viewBox='0 0 360 360' fill='white'>"
    + "".join(f"<rect x='0' y='{250 + k * 9}' width='360' height='0.8'/>" for k in range(5))
    + _NOTE.format(x=40, y=40, r=-8) + _NOTE.format(x=210, y=95, r=10)
    + _NOTE.format(x=120, y=190, r=-4) + _NOTE.format(x=300, y=230, r=6)
    + _NOTE.format(x=70, y=255, r=0)
    + "</svg>")


def _egaliseur(classe=""):
    """Petites barres d'égaliseur animées (HTML)."""
    return f'<span class="sw-eq {classe}" aria-hidden="true">' + "<i></i>" * 5 + "</span>"


def couleur_humeur(humeur):
    return HUMEURS.get(humeur, {"couleur": PALETTE["rose"]})["couleur"]


def appliquer_theme(humeur=None):
    """À appeler en haut de chaque page, après st.set_page_config."""
    p = PALETTE
    accent = couleur_humeur(humeur)
    notes, onde = _NOTES, _ONDE
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@20..48,300..600,0..1,0&display=block');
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

/* Icônes Material dans nos blocs HTML */
.sw-ic {{
  font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal;
  font-size: 1.15em; line-height: 1; display: inline-block; vertical-align: -0.2em;
  letter-spacing: normal; text-transform: none; white-space: nowrap; direction: ltr;
  font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
  -webkit-font-smoothing: antialiased;
}}

/* ================= Motifs musicaux ================= */
/* Fond : notes et portée, très discrètes, qui dérivent lentement */
.stApp::before {{
  content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 0;
  background-image: {notes}; background-size: 360px 360px;
  opacity: 0.035; animation: sw-derive 90s linear infinite;
}}
@keyframes sw-derive {{ from {{ background-position: 0 0; }} to {{ background-position: 360px -360px; }} }}

/* Égaliseur animé (logo, titres de section) */
.sw-eq {{ display: inline-flex; align-items: flex-end; gap: 3px; height: 0.62em;
  margin-left: 0.25em; vertical-align: baseline; }}
.sw-eq i {{ width: 5px; height: 100%; border-radius: 3px; transform-origin: bottom;
  background: linear-gradient(to top, var(--sw-accent), var(--sw-cyan));
  animation: sw-eq 1.1s ease-in-out infinite; }}
.sw-eq i:nth-child(2) {{ animation-delay: -0.35s; animation-duration: 0.9s; }}
.sw-eq i:nth-child(3) {{ animation-delay: -0.6s;  animation-duration: 1.25s; }}
.sw-eq i:nth-child(4) {{ animation-delay: -0.2s;  animation-duration: 1s; }}
.sw-eq i:nth-child(5) {{ animation-delay: -0.8s;  animation-duration: 1.15s; }}
.sw-eq.petit {{ height: 0.7em; gap: 2px; margin: 0 0.35em 0 0; }}
.sw-eq.petit i {{ width: 3px; }}
@keyframes sw-eq {{ 0%, 100% {{ transform: scaleY(0.25); }} 50% {{ transform: scaleY(1); }} }}

/* Forme d'onde sous le slogan */
.sw-onde {{ height: 18px; max-width: 360px; margin: -0.6rem 0 1.2rem;
  background: linear-gradient(90deg, var(--sw-accent), var(--sw-cyan), var(--sw-violet), var(--sw-accent));
  background-size: 300% 100%; animation: sw-glisse 8s linear infinite;
  -webkit-mask: {onde} repeat-x center / auto 100%; mask: {onde} repeat-x center / auto 100%;
  opacity: 0.8; }}
@keyframes sw-glisse {{ from {{ background-position: 0% 0; }} to {{ background-position: 300% 0; }} }}

/* Séparateurs (st.divider) en forme d'onde */
hr {{ border: none !important; height: 14px !important; margin: 1.4rem 0 !important; opacity: 0.45;
  background: linear-gradient(90deg, transparent, var(--sw-accent), var(--sw-cyan), transparent) !important;
  -webkit-mask: {onde} repeat-x center / auto 100%; mask: {onde} repeat-x center / auto 100%; }}

/* Cartes : petite onde en bas, qui s'allume et défile au survol */
.sw-carte::after {{ content: ""; display: block; height: 12px; margin-top: 4px; opacity: 0.22;
  background: linear-gradient(90deg, var(--sw-accent), var(--sw-cyan), var(--sw-violet), var(--sw-accent));
  background-size: 300% 100%;
  -webkit-mask: {onde} repeat-x center / auto 100%; mask: {onde} repeat-x center / auto 100%;
  transition: opacity 0.3s ease; }}
.sw-carte:hover::after {{ opacity: 0.9; animation: sw-glisse 3s linear infinite; }}

/* Barre « En cours d'écoute » : vinyle qui tourne + icône qui pulse */
.sw-barre-titre::before {{ content: ""; display: inline-block; width: 1.05em; height: 1.05em;
  margin-right: 0.45em; vertical-align: -0.17em; border-radius: 50%;
  background:
    radial-gradient(circle, var(--sw-fond) 0 9%, var(--sw-accent) 10% 28%, transparent 29%),
    repeating-radial-gradient(circle, #111 0 1.5px, #2b2b3d 2px 3px);
  box-shadow: 0 0 10px color-mix(in srgb, var(--sw-accent) 50%, transparent);
  animation: sw-tourne 3.2s linear infinite; }}
@keyframes sw-tourne {{ to {{ transform: rotate(360deg); }} }}
.sw-barre-etiquette .sw-ic {{ animation: sw-pulse 1.2s ease-in-out infinite; }}
@keyframes sw-pulse {{ 0%, 100% {{ opacity: 0.55; }} 50% {{ opacity: 1; }} }}

/* Respecte le réglage « réduire les animations » de l'ordinateur */
@media (prefers-reduced-motion: reduce) {{
  .stApp::before, .sw-eq i, .sw-onde, .sw-carte:hover::after, .sw-barre-titre::before,
  .sw-barre-etiquette .sw-ic {{ animation: none !important; }}
}}

/* Masque le menu et le pied de page Streamlit pour un rendu « produit » */
#MainMenu, footer {{ visibility: hidden; }}
</style>
""", unsafe_allow_html=True)


def logo(slogan="La musique qui suit ton humeur"):
    st.markdown(f'<div class="sw-logo">Swime{_egaliseur()}</div>'
                f'<div class="sw-slogan">{icones_html(slogan)}</div><div class="sw-onde"></div>',
                unsafe_allow_html=True)


def titre_section(texte, mot_accent=""):
    st.markdown(f'<p class="sw-section">{_egaliseur("petit")}{icones_html(texte)} <span>{icones_html(mot_accent)}</span></p>',
                unsafe_allow_html=True)


def carte_morceau(titre, artistes, raisons=(), match=None, annee=None):
    """
    HTML d'une carte de morceau. Le lecteur Spotify s'affiche en dessous.
    raisons : liste de (type, texte) venant du moteur, type = genre | humeur | recherche
    """
    icones = {"genre": icone("music_note"), "humeur": "", "recherche": icone("search")}
    streams, source_streams = infos_streams_spotify(titre, artistes)
    artistes = artistes.replace(";", ", ")
    if annee and annee == annee:          # annee == annee : écarte les NaN
        artistes += f" · {int(annee)}"
    badges = "".join(f'<span class="sw-badge {t}">{icones.get(t, "")} {icones_html(txt)}</span>'
                     for t, txt in raisons)
    if match is not None:
        badges += f'<span class="sw-badge match">{match}% match</span>'
    if streams is not None:
        nombre = f"{streams:,}".replace(",", " ")
        precision = ("données 2024" if source_streams == "2024"
                     else "Top 10 000 · date et périmètre non confirmés")
        badges += (f'<span class="sw-badge" style="border-color:#1DB954;color:#1DB954">'
                   f'{icone("headphones")} {nombre} écoutes Spotify · {precision}</span>')
    else:
        badges += ('<span class="sw-badge" style="color:var(--sw-doux)">'
                   'Écoutes Spotify : non disponibles</span>')
    return (f'<div class="sw-carte"><p class="sw-titre">{titre}</p>'
            f'<p class="sw-artiste">{artistes}</p>{badges}</div>')


def compris(elements):
    """Bandeau « J'ai compris : ... » sous la barre de recherche."""
    if not elements:
        return
    puces = "".join(f'<span class="sw-badge humeur">{icones_html(e)}</span>' for e in elements)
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
                f'font-size:0.85rem">{icones_html(label)}</div><div style="font-family:\'Space Grotesk\',sans-serif;'
                f'font-size:2rem;font-weight:700;color:var(--sw-accent)">{icones_html(valeur)}</div></div>',
                unsafe_allow_html=True)
