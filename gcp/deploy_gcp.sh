#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${PROJECT_ID:-}" || -z "${ZONE:-}" || -z "${INSTANCE_NAME:-}" ]]; then
  echo "Usage: PROJECT_ID=<project> ZONE=<zone> INSTANCE_NAME=<name> ./gcp/deploy_gcp.sh"
  exit 1
fi

IMAGE_NAME="gnn-memory-intelligence"
SNAPSHOT_TAR="gnn_vm_snapshot.tar.gz"

echo "Creating startup script and VM configuration..."

gcloud compute instances create "$INSTANCE_NAME" \
  --project="$PROJECT_ID" \
  --zone="$ZONE" \
  --machine-type=n2-standard-8 \
  --image-family=ubuntu-2404-lts \
  --image-project=ubuntu-os-cloud \
  --boot-disk-size=200GB \
  --boot-disk-type=pd-balanced \
  --metadata-from-file startup-script=gcp/startup.sh \
  --tags=http-server,https-server \
  --scopes=https://www.googleapis.com/auth/cloud-platform

echo "VM $INSTANCE_NAME created in project $PROJECT_ID zone $ZONE"
