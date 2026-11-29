"""Mode « Comparaison des modèles » (Personne 2).

Point d'entrée appelé par app.py : render_comparison_page(available_models, options).
La même question est envoyée aux deux modèles avec exactement les mêmes options,
et les deux réponses sont affichées côte à côte.
"""
import json
from datetime import datetime

import streamlit as st

from modules import ollama_client
from modules import hardware_monitor
from modules.interface import stream_with_indicator
from modules import performance


# ------------------------------------------------------------ génération
def generate_answer(model, question, options, placeholder):
    """Envoie la question à un modèle et affiche la réponse en streaming.

    Retourne la réponse et ses mesures, affichées sous la réponse.
    """
    metrics = performance.GenerationMetrics()
    monitor = hardware_monitor.HardwareMonitor()
    result = {"model": model, "answer": "", "error": None, "metrics": None}
    messages = [{"role": "user", "content": question}]
    monitor.start()
    try:
        try:
            result["answer"] = stream_with_indicator(
                placeholder,
                performance.measure_stream(
                    ollama_client.stream_chat_events(model, messages, options), metrics
                ),
                model,
            )
        except ollama_client.OllamaError as exc:
            result["error"] = str(exc)
            placeholder.error(result["error"])  # affiché tout de suite dans la colonne du modèle
    finally:
        monitor.stop()
    result["metrics"] = metrics.to_dict()
    result["metrics"]["hardware"] = monitor.metrics.to_dict()
    return result


# -------------------------------------------------------------- affichage
def _render_result(result):
    if result["error"]:
        st.error(result["error"])
    else:
        st.markdown(result["answer"] or "*Aucune réponse générée.*")
        if result.get("metrics"):
            st.caption(performance.format_metrics(result["metrics"]))


def _render_comparison(comparison):
    """Affiche une comparaison déjà enregistrée (question + deux colonnes)."""
    st.markdown(f"**Question :** {comparison['question']}")
    cols = st.columns(2)
    for col, result in zip(cols, comparison["results"]):
        with col:
            with st.container(border=True):
                st.markdown(f"#### {result['model']}")
                _render_result(result)


def _default_index(models, wanted, fallback):
    for i, name in enumerate(models):
        if name == wanted or name.startswith(wanted + ":"):
            return i
    return min(fallback, len(models) - 1)


def _params_caption(options):
    return (f"Paramètres identiques pour les deux modèles : température {options['temperature']}, "
            f"top-k {options['top_k']}, top-p {options['top_p']}, "
            f"tokens max {options['num_predict']}.")


def _rounded(value):
    return round(value, 2) if isinstance(value, (int, float)) else None


def _build_summary_rows(comparisons):
    rows = []
    for comparison in comparisons:
        for result in comparison.get("results", []):
            metrics = result.get("metrics") or {}
            hardware = metrics.get("hardware") or {}
            rows.append({
                "Date": comparison.get("created_at", ""),
                "Question": comparison.get("question", ""),
                "Modèle": result.get("model", "Inconnu"),
                "État": "Erreur" if result.get("error") else "OK",
                "Temps réponse (s)": _rounded(metrics.get("response_time_s")),
                "TTFT (s)": _rounded(metrics.get("ttft_s")),
                "Tokens générés": metrics.get("generated_tokens"),
                "Tokens/s": _rounded(metrics.get("tokens_per_second")),
                "CPU max (%)": _rounded(hardware.get("cpu_percent_peak")),
                "RAM système max (Mo)": _rounded(hardware.get("system_ram_used_mb_peak")),
                "RAM système max (%)": _rounded(hardware.get("system_ram_percent_peak")),
                "RAM chatbot max (Mo)": _rounded(hardware.get("process_ram_mb_peak")),
                "GPU": hardware.get("gpu_name") or hardware.get("gpu_status") or "Non mesuré",
                "GPU max (%)": _rounded(hardware.get("gpu_utilization_percent_peak")),
                "VRAM max (Mo)": _rounded(hardware.get("gpu_memory_used_mb_peak")),
                "VRAM totale (Mo)": _rounded(hardware.get("gpu_memory_total_mb")),
            })
    return rows


def _build_chart_rows(comparison, metric_key, chart_label):
    rows = []
    for index, result in enumerate(comparison.get("results", [])):
        if result.get("error"):
            continue
        metrics = result.get("metrics") or {}
        value = metrics.get(metric_key)
        if isinstance(value, (int, float)):
            model = result.get("model", f"Modèle {index + 1}")
            rows.append({
                "Modèle": f"{model} ({chr(ord('A') + index)})",
                chart_label: round(value, 2),
            })
    return rows


def _to_column_data(rows):
    if not rows:
        return {}
    return {key: [row.get(key) for row in rows] for key in rows[0]}


def _render_metrics_summary(comparisons):
    summary_rows = _build_summary_rows(comparisons)
    if not summary_rows:
        return

    st.divider()
    st.markdown("### Tableau récapitulatif des performances")
    st.dataframe(_to_column_data(summary_rows), use_container_width=True, hide_index=True)

    st.markdown("### Graphiques comparatifs")
    st.caption("Les graphiques comparent les modèles de la dernière question identique.")
    chart_metrics = (
        ("response_time_s", "Temps de réponse (s)"),
        ("ttft_s", "TTFT (s)"),
        ("tokens_per_second", "Débit (tokens/s)"),
    )
    columns = st.columns(len(chart_metrics))
    for column, (metric_key, chart_label) in zip(columns, chart_metrics):
        with column:
            st.markdown(f"**{chart_label}**")
            chart_rows = _build_chart_rows(comparisons[0], metric_key, chart_label)
            if chart_rows:
                st.bar_chart(
                    _to_column_data(chart_rows),
                    x="Modèle",
                    y=chart_label,
                    height=240,
                )
            else:
                st.info(f"Aucune mesure disponible pour {chart_label.lower()}.")


# ------------------------------------------------------- point d'entrée
def render_comparison_page(available_models, options):
    st.markdown('<div class="enset-kicker">Espace comparaison</div>', unsafe_allow_html=True)
    st.markdown('<div class="enset-heading">Comparer les modèles</div>', unsafe_allow_html=True)
    st.markdown('<div class="enset-subtitle">Une question, deux modèles, les mêmes paramètres.</div>',
                unsafe_allow_html=True)

    ok, error = ollama_client.check_service()
    if not ok:
        st.error(error)
        return
    if not available_models:
        st.warning("Aucun modèle de conversation n'est installé. Exemple : ollama pull llama3.2")
        return

    history = st.session_state.setdefault("comparisons", [])
    # Un modèle désinstallé entre-temps ne doit pas casser les sélecteurs
    for key in ("compare_model_a", "compare_model_b"):
        if st.session_state.get(key) not in available_models:
            st.session_state.pop(key, None)

    col_a, col_b = st.columns(2)
    model_a = col_a.selectbox("Modèle A", available_models, key="compare_model_a",
                              index=_default_index(available_models, "llama3.2", 0))
    model_b = col_b.selectbox("Modèle B", available_models, key="compare_model_b",
                              index=_default_index(available_models, "qwen:0.5b", 1))
    if model_a == model_b:
        st.info("Les deux modèles sont identiques : choisissez deux modèles différents pour les comparer.")

    with st.form("comparison_form", clear_on_submit=False):
        question = st.text_area("Votre question", height=110,
                                placeholder="Ex. : Explique la différence entre une liste et un tuple en Python.")
        submitted = st.form_submit_button("Comparer", type="primary", use_container_width=True)
    st.caption(_params_caption(options))

    if submitted:
        question = question.strip()
        if not question:
            st.warning("Saisissez une question avant de lancer la comparaison.")
        else:
            st.markdown(f"**Question :** {question}")
            cols = st.columns(2)
            results = []
            # Génération l'une après l'autre : les deux modèles disposent ainsi
            # des mêmes ressources de la machine (mesures comparables pour P3).
            for col, model in zip(cols, (model_a, model_b)):
                with col:
                    with st.container(border=True):
                        st.markdown(f"#### {model}")
                        result = generate_answer(model, question, options, st.empty())
                        results.append(result)
                        if not result["error"] and result.get("metrics"):
                            st.caption(performance.format_metrics(result["metrics"]))
            history.insert(0, {
                "question": question,
                "options": dict(options),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "results": results,
            })
            previous = history[1:]
    else:
        if history:
            _render_comparison(history[0])
        previous = history[1:]

    if previous:
        st.divider()
        st.markdown("### Comparaisons précédentes")
        for comp in previous:
            with st.expander(f"{comp['created_at']} — {comp['question'][:60]}"):
                _render_comparison(comp)

    if history:
        st.download_button("Exporter les comparaisons (JSON)",
                           data=json.dumps(history, ensure_ascii=False, indent=2),
                           file_name="comparaisons.json", mime="application/json")
        _render_metrics_summary(history)
