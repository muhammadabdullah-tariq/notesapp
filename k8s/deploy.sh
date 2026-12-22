#!/usr/bin/env bash
# Deploys the Notes App to the current Kubernetes cluster, pulling images from Docker Hub.
# Usage: ./k8s/deploy.sh [image-tag]
set -euo pipefail

IMAGE_TAG="${1:-latest}"
NAMESPACE=notesapp
cd "$(dirname "$0")"

kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || kubectl create namespace "$NAMESPACE"

# Create random passwords once. They stay in the cluster and are never saved in Git.
if ! kubectl -n "$NAMESPACE" get secret notesapp-secret >/dev/null 2>&1; then
  kubectl -n "$NAMESPACE" create secret generic notesapp-secret \
    --from-literal=DB_PASS="$(openssl rand -hex 16)" \
    --from-literal=JWT_SECRET="$(openssl rand -hex 32)"
fi

# Fill in the image tag and apply, waiting for each tier before the next.
deploy() {
  sed "s|IMAGE_TAG|$IMAGE_TAG|" "$1" | kubectl -n "$NAMESPACE" apply -f -
  kubectl -n "$NAMESPACE" rollout status "deployment/$2" --timeout=300s
}
deploy database.yaml db
deploy backend.yaml backend
deploy frontend.yaml frontend

kubectl -n "$NAMESPACE" get pods,svc
echo "Open http://localhost:8080 or http://<your local IP>:8080"
