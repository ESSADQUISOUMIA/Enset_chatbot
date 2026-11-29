
import streamlit as st

from modules import conversations as conv_mgr
from modules import hardware_monitor
from modules import interface as ui
from modules import ollama_client
from modules import performance
from modules.styles import apply_styles

st.set_page_config(page_title="ENSET Chatbot", layout="wide", initial_sidebar_state="expanded")
apply_styles()
conv_mgr.init_conversations()

# ------------------------------------- détection des modèles installés (P2)
# On remplace le contenu de la liste (et non la liste elle-même) pour que
# interface.py voie aussi les modèles détectés.
try:
    installed = ollama_client.get_installed_models()
    ollama_error = None if installed else (
        "Ollama fonctionne, mais aucun modèle de conversation n'est installé. "
        "Exemple : ollama pull llama3.2")
except ollama_client.OllamaError as exc:
    installed, ollama_error = [], str(exc)
if installed:
    ui.AVAILABLE_MODELS[:] = installed

# Le modèle sélectionné doit toujours être valide avant l'affichage du sélecteur
if st.session_state.get("selected_model") not in ui.AVAILABLE_MODELS:
    st.session_state.selected_model = ui.AVAILABLE_MODELS[0]

mode = ui.render_conversation_sidebar()

st.sidebar.divider()
if ollama_error:
    st.sidebar.error("Ollama : indisponible")
    if mode == ui.MODE_CHAT:  # la page Comparaison affiche sa propre alerte
        st.error(ollama_error)
else:
    st.sidebar.caption(f"Ollama : connecté — {len(installed)} modèle(s) installé(s)")

# ------------------------------------------------ options de configuration
with st.sidebar.expander("Paramètres du modèle", expanded=False):
    selected_model = st.selectbox("Modèle", ui.AVAILABLE_MODELS, key="selected_model")
    temperature = st.slider("Température", 0.0, 2.0, 0.7, 0.1)
    top_k = st.slider("Top-k", 1, 100, 40, 1)
    top_p = st.slider("Top-p", 0.0, 1.0, 0.9, 0.05)
    max_tokens = st.slider("Nombre maximal de tokens", 1, 2048, 512, 1)

options = {"temperature": temperature, "top_k": top_k, "top_p": top_p, "num_predict": max_tokens}

# ------------------------------------------------------ mode comparaison
if mode == ui.MODE_COMPARE:
    try:
        from modules.model_comparison import render_comparison_page  
    except ImportError:
        render_comparison_page = None

    if render_comparison_page:
        render_comparison_page(ui.AVAILABLE_MODELS, options)
    else:
        st.markdown('<div class="enset-kicker">Espace comparaison</div>', unsafe_allow_html=True)
        st.markdown('<div class="enset-heading">Comparer les modèles</div>', unsafe_allow_html=True)
        
    st.stop()


# ------------------------------------------------------------ mode chat
def token_stream(model, messages, opts):
    """Événements Ollama, y compris les statistiques du dernier événement."""
    yield from ollama_client.stream_chat_events(model, messages, opts)


conversation = conv_mgr.get_current_conversation()
hero_slot = ui.render_conversation_history(conversation)  # None si des messages existent déjà

if hero_slot is not None:
    # Conversation vide : barre de saisie centrée dans la page
    input_slot = st.empty()
    with input_slot.container():
        _, center, _ = st.columns([1, 20, 1])
        with center:
            prompt = st.chat_input("Écrivez votre message...", key="chat_input_center")
else:
    # Discussion commencée : barre de saisie classique, fixée en bas
    input_slot = None
    prompt = st.chat_input("Écrivez votre message...", key="chat_input_bottom")

if prompt and prompt.strip():
    prompt = prompt.strip()
    if hero_slot is not None:  # 
        hero_slot.empty()
        input_slot.empty()
    with st.chat_message("user"):
        st.markdown(prompt)
    conv_mgr.add_message("user", prompt, model=selected_model)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        metrics = performance.GenerationMetrics()
        answer = ""
        generation_failed = False
        monitor = hardware_monitor.HardwareMonitor()
        monitor.start()
        try:
            try:
                answer = ui.stream_with_indicator(
                    placeholder,
                    performance.measure_stream(
                        token_stream(
                            selected_model, conv_mgr.get_messages_for_model(), options
                        ),
                        metrics,
                    ),
                    selected_model,
                )
            except Exception as exc:
                generation_failed = True
                placeholder.empty()
                st.error(str(ollama_client.to_ollama_error(exc, selected_model)))
        finally:
            monitor.stop()
        if answer:
            measured_metrics = metrics.to_dict()
            measured_metrics["hardware"] = monitor.metrics.to_dict()
            conv_mgr.add_message(
                "assistant", answer, model=selected_model, metrics=measured_metrics
            )
            st.caption(f"Modèle : {selected_model}")
        if not generation_failed:
            st.rerun()  
