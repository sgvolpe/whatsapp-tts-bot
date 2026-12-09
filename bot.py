"""
Bot de WhatsApp: recibe texto y responde con un audio (texto a voz).

Flujo:
  1. Meta envía el mensaje del usuario al webhook (POST /webhook).
  2. Se genera el audio con Google Cloud TTS (OGG/Opus, sin ffmpeg).
  3. Se sube el audio a Meta y se envía como mensaje de tipo audio.
"""

import base64
import hashlib
import hmac
import logging
import os
from pathlib import Path

import requests
from flask import Flask, abort, request

# ---------- Configuración (variables de entorno) ----------
VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]            # lo inventás vos
APP_SECRET = os.environ["META_APP_SECRET"]           # Meta > App > Configuración básica
WA_TOKEN = os.environ["WA_ACCESS_TOKEN"]             # token de acceso de WhatsApp
PHONE_NUMBER_ID = os.environ["WA_PHONE_NUMBER_ID"]   # ID del número en Meta
GOOGLE_API_KEY = os.environ["GOOGLE_TTS_API_KEY"]    # API key de Google Cloud TTS

VOICE_NAME = os.environ.get("TTS_VOICE", "es-US-Neural2-B")
VOICE_LANG = os.environ.get("TTS_LANG", "es-US")
GRAPH_URL = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}"
CACHE_DIR = Path(os.environ.get("CACHE_DIR", "audio_cache"))
CACHE_DIR.mkdir(exist_ok=True)
MAX_CHARS = 500  # límite para controlar costos

# Frases rápidas: el usuario escribe el número y se envía el audio.
QUICK_PHRASES = {
    "1": "Necesito ayuda, por favor.",
    "2": "Tengo sed.",
    "3": "Llamá a mi familia.",
    "4": "Necesito ir al baño.",
    "5": "Me siento mal, llamen a emergencias.",
}

HELP_TEXT = (
    "Escribí un mensaje y te lo devuelvo en audio.\n"
    "Frases rápidas: " + ", ".join(f"{k} = {v}" for k, v in QUICK_PHRASES.items())
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("wa-tts")
app = Flask(__name__)


# ---------- Texto a voz ----------
def synthesize(text: str) -> bytes:
    """Devuelve audio OGG/Opus. Usa caché en disco para frases repetidas."""
    key = hashlib.sha256(f"{VOICE_NAME}|{text}".encode()).hexdigest()
    cached = CACHE_DIR / f"{key}.ogg"
    if cached.exists():
        return cached.read_bytes()

    resp = requests.post(
        "https://texttospeech.googleapis.com/v1/text:synthesize",
        params={"key": GOOGLE_API_KEY},
        json={
            "input": {"text": text},
            "voice": {"languageCode": VOICE_LANG, "name": VOICE_NAME},
            "audioConfig": {"audioEncoding": "OGG_OPUS"},
        },
        timeout=30,
    )
    resp.raise_for_status()
    audio = base64.b64decode(resp.json()["audioContent"])
    cached.write_bytes(audio)
    return audio


# ---------- WhatsApp ----------
def wa_headers() -> dict:
    return {"Authorization": f"Bearer {WA_TOKEN}"}


def send_text(to: str, body: str) -> None:
    requests.post(
        f"{GRAPH_URL}/messages",
        headers=wa_headers(),
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        },
        timeout=30,
    ).raise_for_status()


def send_audio(to: str, audio: bytes) -> None:
    # 1) subir el audio
    up = requests.post(
        f"{GRAPH_URL}/media",
        headers=wa_headers(),
        data={"messaging_product": "whatsapp", "type": "audio/ogg"},
        files={"file": ("voz.ogg", audio, "audio/ogg")},
        timeout=60,
    )
    up.raise_for_status()
    media_id = up.json()["id"]

    # 2) enviarlo
    requests.post(
        f"{GRAPH_URL}/messages",
        headers=wa_headers(),
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "audio",
            "audio": {"id": media_id},
        },
        timeout=30,
    ).raise_for_status()


def handle_message(msg: dict) -> None:
    sender = msg["from"]

    if msg.get("type") != "text":
        send_text(sender, "Por ahora solo entiendo mensajes de texto.\n" + HELP_TEXT)
        return

    text = msg["text"]["body"].strip()
    if text.lower() in {"hola", "ayuda", "help", "menu", "menú"}:
        send_text(sender, HELP_TEXT)
        return

    text = QUICK_PHRASES.get(text, text)
    if len(text) > MAX_CHARS:
        send_text(sender, f"El mensaje es muy largo (máximo {MAX_CHARS} caracteres).")
        return

    send_audio(sender, synthesize(text))


# ---------- Webhook ----------
def valid_signature(raw_body: bytes) -> bool:
    header = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header, expected)


@app.get("/webhook")
def verify():
    """Meta llama a esto una vez para validar la URL."""
    if (
        request.args.get("hub.mode") == "subscribe"
        and request.args.get("hub.verify_token") == VERIFY_TOKEN
    ):
        return request.args.get("hub.challenge", ""), 200
    abort(403)


@app.post("/webhook")
def receive():
    if not valid_signature(request.get_data()):
        abort(403)

    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                try:
                    handle_message(msg)
                except Exception:
                    log.exception("Error procesando mensaje")
    # Siempre 200, o Meta reintenta el envío.
    return "ok", 200


@app.get("/")
def health():
    return "ok", 200


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)))
