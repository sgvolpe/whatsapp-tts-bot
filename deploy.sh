#!/usr/bin/env bash
# Despliega el bot en Google Cloud Run.
# Uso:
#   export PROJECT_ID=mi-proyecto
#   export VERIFY_TOKEN=... META_APP_SECRET=... WA_ACCESS_TOKEN=... \
#          WA_PHONE_NUMBER_ID=... GOOGLE_TTS_API_KEY=...
#   ./deploy.sh
set -euo pipefail

: "${PROJECT_ID:?Falta PROJECT_ID}"
for v in VERIFY_TOKEN META_APP_SECRET WA_ACCESS_TOKEN WA_PHONE_NUMBER_ID GOOGLE_TTS_API_KEY; do
  : "${!v:?Falta la variable $v}"
done

REGION="${REGION:-us-central1}"   # us-central1 aprovecha mejor el nivel gratuito
SERVICE="${SERVICE:-whatsapp-tts-bot}"

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com texttospeech.googleapis.com

# El delimitador ^@^ evita problemas si algún valor tiene comas.
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 3 \
  --cpu 1 --memory 512Mi \
  --timeout 60 \
  --set-env-vars "^@^VERIFY_TOKEN=${VERIFY_TOKEN}@META_APP_SECRET=${META_APP_SECRET}@WA_ACCESS_TOKEN=${WA_ACCESS_TOKEN}@WA_PHONE_NUMBER_ID=${WA_PHONE_NUMBER_ID}@GOOGLE_TTS_API_KEY=${GOOGLE_TTS_API_KEY}"

URL=$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(status.url)')
echo
echo "Listo. Webhook para Meta: ${URL}/webhook"
