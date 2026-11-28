"""
Commande vocale de Swime : transforme un message vocal en texte avec Whisper.

Installation :  pip install faster-whisper
Le modèle (~150 Mo pour "base") est téléchargé automatiquement au premier usage.
Le texte obtenu est envoyé au même analyseur que la barre de recherche.
"""

import tempfile

import streamlit as st

MODELE = "base"   # "tiny" = plus rapide, "small" = plus précis


def whisper_disponible():
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


@st.cache_resource(show_spinner="Chargement de la reconnaissance vocale...")
def _charger_modele():
    from faster_whisper import WhisperModel
    return WhisperModel(MODELE, device="cpu", compute_type="int8")


def transcrire(fichier_audio):
    """fichier_audio : l'objet renvoyé par st.audio_input. Renvoie le texte reconnu."""
    modele = _charger_modele()
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        tmp.write(fichier_audio.getvalue())
        tmp.flush()
        segments, _ = modele.transcribe(tmp.name, language="fr", vad_filter=True)
        return " ".join(s.text.strip() for s in segments).strip()
