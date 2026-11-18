#!/bin/sh
# Crée le bucket s'il n'existe pas encore (idempotent).
set -eu

ENDPOINT="http://s3:9000"

if aws --endpoint-url "$ENDPOINT" s3api head-bucket --bucket "$S3_BUCKET" 2>/dev/null; then
  echo "Bucket '$S3_BUCKET' déjà présent."
else
  aws --endpoint-url "$ENDPOINT" s3api create-bucket --bucket "$S3_BUCKET"
  echo "Bucket '$S3_BUCKET' créé."
fi
