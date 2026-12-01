"""
Swime — la musique qui suit ton humeur.

Lancer :  py -m streamlit run app.py      (Windows)
          python -m streamlit run app.py  (Mac / Linux)
Le dataset doit être dans data/

Ce fichier gère la navigation en haut de page (selon que l'utilisateur est
connecté ou non) et le menu Profil commun. Chaque page est un fichier de pages/.
"""

import streamlit as st

from swime import etat
from swime.theme import HUMEURS, appliquer_theme, icone

st.set_page_config(page_title="Swime", page_icon=":material/graphic_eq:", layout="wide")
e = st.session_state
# -- Écran de chargement Swime (avant la navigation Streamlit) ----------------
if not e.get("_catalogue_pret_session"):
    ecran_chargement = st.empty()
    ecran_chargement.html("""
    <style>
      /* La navigation de pages intégrée à Streamlit ne doit jamais apparaître. */
      [data-testid="stSidebar"], [data-testid="stSidebarNav"],
      [data-testid="stHeader"], [data-testid="stToolbar"], footer { display: none !important; }
      [data-testid="stAppViewContainer"], [data-testid="stMain"], .stApp {
        margin: 0 !important; padding: 0 !important; background: #0b0a15 !important;
      }
      .stSpinner { display: none !important; }
      .swime-loader {
        position: fixed; inset: 0; z-index: 999999;
        display: flex; align-items: center; justify-content: center;
        overflow: hidden; color: #f7f4ff;
        background: radial-gradient(ellipse at 50% 42%, #30204e 0%, #171326 43%, #0b0a15 100%);
        font-family: 'Space Grotesk', 'Segoe UI', sans-serif;
      }
      .swime-loader::before, .swime-loader::after {
        content: ''; position: absolute; width: 440px; height: 440px; border-radius: 50%;
        filter: blur(100px); opacity: .2; animation: swime-drift 5s ease-in-out infinite alternate;
      }
      .swime-loader::before { background: #e94d91; top: -240px; left: -130px; }
      .swime-loader::after { background: #8462ff; right: -180px; bottom: -260px; animation-delay: -2s; }
      .swime-loader-card { position: relative; z-index: 1; text-align: center; padding: 48px 28px; }
      .swime-loader-brand { font-size: clamp(42px, 7vw, 68px); font-weight: 750; letter-spacing: -3px;
        background: linear-gradient(110deg, #ff6b9f, #a788ff); color: transparent;
        background-clip: text; -webkit-background-clip: text; }
      .swime-loader-icon { font-size: 34px; margin-bottom: 12px; filter: drop-shadow(0 0 18px #b58aff); }
      .swime-loader-title { margin-top: 20px; font-size: clamp(18px, 2.4vw, 24px); font-weight: 600; }
      .swime-loader-note { margin-top: 10px; color: #b6aecb; font-size: 14px; }
      .swime-eq { height: 42px; display: flex; align-items: center; justify-content: center; gap: 5px; margin-top: 28px; }
      .swime-eq i { display: block; width: 5px; border-radius: 8px; background: linear-gradient(#ff6b9f, #9d7cff);
        animation: swime-equalize .9s ease-in-out infinite alternate; }
      .swime-eq i:nth-child(1), .swime-eq i:nth-child(7) { height: 13px; animation-delay: -.6s; }
      .swime-eq i:nth-child(2), .swime-eq i:nth-child(6) { height: 23px; animation-delay: -.3s; }
      .swime-eq i:nth-child(3), .swime-eq i:nth-child(5) { height: 32px; animation-delay: -.75s; }
      .swime-eq i:nth-child(4) { height: 40px; }
      @keyframes swime-equalize { to { transform: scaleY(.35); opacity: .65; } }
      @keyframes swime-drift { to { transform: translate(35px, 25px) scale(1.15); } }
      @media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; } }
    </style>
    <div class="swime-loader">
      <div class="swime-loader-card">
        <div class="swime-loader-icon"><svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#d9c6ff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 14v-2a9 9 0 0 1 18 0v2"/><rect x="2.5" y="14" width="5" height="7" rx="2"/><rect x="16.5" y="14" width="5" height="7" rx="2"/></svg></div>
        <div class="swime-loader-brand">Swime</div>
        <div class="swime-eq"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
        <div class="swime-loader-title">On prépare ton univers musical</div>
        <div class="swime-loader-note">La première écoute peut prendre quelques instants…</div>
      </div>
    </div>
    """)
connecte = etat.uid() is not None

# -- Pages --------------------------------------------------------------------
lien_partage = "pl" in st.query_params
page_partage = st.Page("pages/partage.py", title="Playlist partagée", icon=":material/share:",
                       default=lien_partage)

if connecte:
    pages = [
        st.Page("pages/pour_toi.py", title="Pour toi", icon=":material/headphones:", default=not lien_partage),
        st.Page("pages/explorer.py", title="Explorer les genres", icon=":material/explore:"),
        st.Page("pages/playlists.py", title="Mes playlists", icon=":material/queue_music:"),
        st.Page("pages/wrapped.py", title="Mon Wrapped", icon=":material/insights:"),
        st.Page("pages/evaluation.py", title="Évaluation", icon=":material/analytics:"),
        st.Page("pages/compte.py", title="Mon compte", icon=":material/account_circle:"),
    ]
else:
    pages = [st.Page("pages/connexion.py", title="Connexion", icon=":material/login:",
                     default=not lien_partage)]
if lien_partage:
    pages.insert(0, page_partage)
navigation = st.navigation(pages, position="top")

if not e.get("_catalogue_pret_session"):
    try:
        moteur = etat.moteur()
        e["_catalogue_pret_session"] = True
    finally:
        ecran_chargement.empty()
else:
    moteur = etat.moteur()
e.setdefault("humeur", "fete")
e.setdefault("graine", 0)
e.setdefault("max_artiste", "Illimité")

appliquer_theme(e.humeur)

# -- En-tête commun : marque à gauche, profil à droite --------------------------
marque, espace, profil = st.columns([1.5, 6, 2.5], vertical_alignment="center")
with marque:
    st.markdown('<p style="font-family:\'Space Grotesk\',sans-serif;font-size:1.7rem;'
                'font-weight:700;color:var(--sw-accent);margin:0">' + icone("graphic_eq") + ' Swime</p>',
                unsafe_allow_html=True)
if connecte:
    with profil:
        with st.popover(f"{e.pseudo} · Profil", icon=":material/account_circle:", width="stretch"):
            if st.button("Se déconnecter", icon=":material/logout:", width="stretch"):
                etat.deconnecter()
                st.rerun()
            st.markdown("### Tes préférences")
            st.multiselect("Tes genres", moteur.genres, key="genres")
            choix = st.pills("Ton humeur", list(HUMEURS), default=e.humeur,
                             format_func=lambda h: HUMEURS[h]["label"])
            if choix:
                e.humeur = choix
            st.slider("Découverte", 0.0, 1.0, step=0.1, key="decouverte",
                      help="0 = uniquement tes genres · 1 = ouvert aux genres proches")
            st.select_slider("Sons max par artiste", options=[1, 2, 3, 5, 10, "Illimité"],
                             key="max_artiste",
                             help="Pour varier les artistes, ou afficher tous les sons d'un artiste.")
            etat.sauvegarder_profil()
            _, nom_pl = etat.playlist_active()
            st.caption(f":material/queue_music: Playlist active : **{nom_pl}** · :material/favorite: {len(etat.aimes())} aimés")

# Barre « En cours d'écoute » : placée avant la page pour rester identique d'une page
# à l'autre (la musique continue quand on change de page)
etat.barre_ecoute()

navigation.run()






