"""Client Ollama robuste (Personne 2).

Ce module ne fait aucun affichage Streamlit : il parle à Ollama et transforme
les erreurs techniques en messages clairs, en français, pour l'interface.
"""
import httpx  # installé avec ollama
import ollama

# Modèles présentés en premier dans les listes (ceux de l'étude comparative)
PREFERRED_MODELS = ["llama3.2", "qwen:0.5b"]

# Les modèles d'embedding ne savent pas discuter : on les retire des listes
_EMBEDDING_MARKERS = ("embed", "bge-", "minilm")


class OllamaError(Exception):
    """Erreur Ollama avec un message lisible par l'utilisateur."""


class OllamaUnavailableError(OllamaError):
    """Le service Ollama ne répond pas."""


class ModelNotFoundError(OllamaError):
    """Le modèle demandé n'est pas installé."""


# ----------------------------------------------------------- traduction
def to_ollama_error(exc, model=None):
    """Convertit n'importe quelle exception en OllamaError avec un message clair."""
    if isinstance(exc, OllamaError):
        return exc
    # ollama.list() lève ConnectionError, mais en streaming c'est httpx.ConnectError qui remonte
    if isinstance(exc, (ConnectionError, httpx.ConnectError)):
        return OllamaUnavailableError(
            "Le service Ollama est inaccessible. Lancez l'application Ollama "
            "ou exécutez « ollama serve » dans un terminal, puis réessayez."
        )
    if isinstance(exc, ollama.ResponseError):
        if exc.status_code == 404:
            name = model or "demandé"
            return ModelNotFoundError(
                f"Le modèle « {name} » n'est pas installé. "
                f"Installez-le avec : ollama pull {model or '<modèle>'}"
            )
        return OllamaError(f"Ollama a renvoyé une erreur ({exc.status_code}) : {exc.error}")
    return OllamaError(f"Erreur inattendue pendant la génération : {exc}")


# ------------------------------------------------------------ service
def check_service():
    """Retourne (True, None) si Ollama répond, sinon (False, message d'erreur)."""
    try:
        ollama.list()
        return True, None
    except Exception as exc:
        return False, str(to_ollama_error(exc))


def _is_chat_model(name):
    return not any(marker in name.lower() for marker in _EMBEDDING_MARKERS)


def _sort_key(name):
    """Modèles préférés d'abord (dans l'ordre de PREFERRED_MODELS), puis ordre alphabétique."""
    base = name.removesuffix(":latest")
    if base in PREFERRED_MODELS:
        return (0, PREFERRED_MODELS.index(base), name)
    return (1, 0, name)


def get_installed_models():
    """Noms des modèles de conversation réellement installés.

    Lève OllamaUnavailableError si le service ne répond pas.
    Le suffixe « :latest » est retiré (llama3.2:latest -> llama3.2), comme dans Ollama.
    """
    try:
        response = ollama.list()
    except Exception as exc:
        raise to_ollama_error(exc) from exc
    names = [m.model.removesuffix(":latest") for m in response.models if m.model]
    return sorted((n for n in names if _is_chat_model(n)), key=_sort_key)


# --------------------------------------------------------- génération
def stream_chat_events(model, messages, options=None):
    """Générateur des événements Ollama, y compris les statistiques finales."""
    try:
        yield from ollama.chat(model=model, messages=messages, options=options or {}, stream=True)
    except Exception as exc:
        raise to_ollama_error(exc, model) from exc


def stream_chat(model, messages, options=None):
    """Générateur compatible qui renvoie uniquement le texte de la réponse."""
    for chunk in stream_chat_events(model, messages, options):
        message = chunk.get("message") if isinstance(chunk, dict) else chunk.message
        content = message.get("content", "") if isinstance(message, dict) else message.content
        yield content or ""
