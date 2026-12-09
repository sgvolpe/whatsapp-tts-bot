# WhatsApp TTS Bot

Bot de WhatsApp que convierte mensajes de texto en audio (texto a voz), pensado
como herramienta de comunicación para personas que no pueden hablar.
El usuario escribe, el bot responde con una nota de voz que se puede reenviar.

## Cómo funciona

1. Meta envía cada mensaje entrante al webhook (`POST /webhook`).
2. El bot genera el audio con Google Cloud Text-to-Speech (OGG/Opus).
3. Sube el audio a la API de WhatsApp y lo envía al usuario.

Incluye frases rápidas (escribir `1` a `5`), caché de audios, validación de
firma de Meta y límite de 500 caracteres por mensaje.

## Estructura

```
bot.py            # servidor Flask (webhook + TTS + envío)
requirements.txt  # dependencias
Dockerfile        # imagen para Cloud Run
deploy.sh         # despliegue a Google Cloud Run
.env.example      # variables de entorno necesarias
```

## Desarrollo local

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && set -a && source .env && set +a
python bot.py
ngrok http 5000     # URL pública HTTPS para Meta
```

## Conectar con Meta

1. En Meta for Developers > WhatsApp > Configuration, configurá la URL
   `https://TU-URL/webhook` y tu `VERIFY_TOKEN`.
2. Suscribite al campo `messages`.
3. Agregá tu número como destinatario de prueba y escribile al número de prueba.

## Despliegue en Google Cloud Run

```
export PROJECT_ID=mi-proyecto
set -a && source .env && set +a
./deploy.sh
```

El script imprime la URL del webhook. Usa `us-central1`, `min-instances 0` y
`max-instances 3` para mantenerse dentro del nivel gratuito y limitar abusos.

## Notas

- El token temporal de Meta dura 24 h; para producción creá un token permanente
  con un usuario del sistema y verificá el negocio.
- Restringí la API key de Google a Text-to-Speech y configurá una alerta de
  presupuesto en Google Cloud.
- Para producción, pasá los secretos a Secret Manager.
- Cloud Run tiene disco efímero: la caché de audios se pierde al reiniciar.
- Verificá que la voz `es-US-Neural2-B` siga disponible y probá otras.
