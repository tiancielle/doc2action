"""
Quick Gemini key/model check, independent of the processing pipeline.

Usage (from the backend folder, with .venv activated):
    python scripts/test_gemini.py                 # uses GEMINI_MODEL from .env
    python scripts/test_gemini.py --model gemini-3.6-flash
    python scripts/test_gemini.py --list          # list models available for this key

Without --model, if GEMINI_MODEL fails, the GEMINI_FALLBACK_MODELS are tried too.
Exit code: 0 = a model answered, 1 = failure.
"""
import argparse
import os
import sys
import time

# Allow "from app.config import settings" when run as a script from backend/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402
from app.config import settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Test the Gemini API key and model")
    parser.add_argument("--model", default=None, help="model to call (default: GEMINI_MODEL, then fallbacks)")
    parser.add_argument("--timeout", type=int, default=45, help="timeout per call in seconds (default: 45)")
    parser.add_argument("--list", action="store_true", help="list models that support generateContent")
    args = parser.parse_args()

    key = settings.gemini_api_key
    if not key:
        print("ERREUR: GEMINI_API_KEY est vide (backend/.env non chargé ?)")
        return 1
    # Never print the key itself
    print(f"Clé chargée : préfixe '{key[:3]}…', longueur {len(key)}")
    print(f"SDK google-genai : {genai.__version__}")

    # attempts=1: no hidden SDK retries, so each result reflects one real call
    client = genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=args.timeout * 1000, retry_options=types.HttpRetryOptions(attempts=1)))

    if args.list:
        names = [m.name.split("/")[-1] for m in client.models.list()
                 if "generateContent" in (m.supported_actions or [])]
        print(f"{len(names)} modèles disponibles :")
        for name in names:
            print(f"  - {name}")
        return 0

    if args.model:
        models = [args.model]
    else:
        fallbacks = [m.strip() for m in settings.gemini_fallback_models.split(",") if m.strip()]
        models = list(dict.fromkeys([settings.gemini_model, *fallbacks]))

    for model in models:
        if try_model(client, model):
            if model != settings.gemini_model:
                print(f"=> GEMINI_MODEL ({settings.gemini_model}) indisponible, mais le secours '{model}' fonctionne :")
                print("   le pipeline basculera automatiquement dessus.")
            return 0
    return 1


def try_model(client, model: str) -> bool:
    print(f"Modèle : {model}")
    started = time.monotonic()
    try:
        response = client.models.generate_content(model=model, contents="Reply only: OK")
    except KeyboardInterrupt:
        raise
    except Exception as e:
        print(f"  ÉCHEC après {time.monotonic() - started:.1f}s -> {type(e).__name__}: {str(e)[:200]}")
        code = getattr(e, "code", None)
        if code in (401, 403):
            print("  => Problème d'authentification : vérifiez GEMINI_API_KEY.")
        elif code == 404:
            print("  => Modèle introuvable : lancez avec --list et corrigez GEMINI_MODEL.")
        elif code in (429, 500, 503, 504) or "timed out" in str(e).lower():
            print("  => Quota, surcharge ou délai dépassé côté Google.")
        return False

    print(f"  Réponse ({time.monotonic() - started:.1f}s) : {response.text!r}")
    print("  SUCCÈS : la clé et le modèle fonctionnent.")
    return True


if __name__ == "__main__":
    sys.exit(main())
