#!/usr/bin/env bash
# EC2 배포 디렉터리(~/nailroad)에서 AI 분류 서버 컨테이너만 새 이미지로 교체합니다.
# ai 서비스는 BE 레포의 compose-prod.yaml에 ai 프로필로 정의되어 있어 BE 배포는 이 컨테이너를 건드리지 않습니다.
set -euo pipefail

image=${1:?Usage: bash deploy-ai.sh IMAGE}
compose_file=compose-prod.yaml

log() {
  printf '[deploy-ai] %s\n' "$1"
}

if [[ ! -f .env || ! -f "$compose_file" ]]; then
  echo "Run this script from the EC2 deployment directory after the initial setup." >&2
  exit 1
fi

# BE 배포와 같은 잠금을 써서 두 배포가 동시에 .env와 컨테이너를 바꾸지 않게 합니다.
log "Waiting for the deployment lock."
exec 9> .deploy.lock
flock -w 300 9

compose=(docker compose --profile ai -f "$compose_file")
if ! AI_IMAGE="$image" "${compose[@]}" config --services | grep -Fxq ai; then
  echo "$compose_file has no ai service. Deploy the BE change that adds it first." >&2
  exit 1
fi

# 실패하면 되돌릴 수 있도록 마지막으로 검증된 이미지를 기억합니다.
previous_image=$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?AI_IMAGE[[:space:]]*=[[:space:]]*//p' .env | tail -n 1)

# EC2의 IAM 역할로 대상 ECR에 로그인한 뒤 이미지를 내려받습니다.
registry=${image%%/*}
if [[ "$registry" =~ ^[0-9]{12}\.dkr\.ecr\.([a-z0-9-]+)\.amazonaws\.com$ ]]; then
  region=${BASH_REMATCH[1]}
  log "Authenticating to Amazon ECR in $region."
  aws ecr get-login-password --region "$region" |
    docker login --username AWS --password-stdin "$registry"
fi

log "Pulling AI image $image."
AI_IMAGE="$image" "${compose[@]}" pull ai

# 다른 서비스는 그대로 두고 ai만 교체한 뒤 헬스체크가 통과할 때까지 기다립니다.
start_ai() {
  log "Starting the AI service with image $1."
  AI_IMAGE="$1" "${compose[@]}" up -d --no-deps --wait --wait-timeout 120 ai
}

# 검증에 성공하면 임시 파일을 완성한 뒤 .env를 교체해 새 AI_IMAGE를 저장합니다.
save_verified_image() {
  log "Saving the verified AI image."
  updated_env=$(mktemp .env.XXXXXX) || return
  trap 'rm -f -- "$updated_env"' EXIT
  sed -E '/^[[:space:]]*(export[[:space:]]+)?AI_IMAGE[[:space:]]*=/d' .env > "$updated_env" || return
  printf '\nAI_IMAGE=%s\n' "$image" >> "$updated_env" || return
  mv "$updated_env" .env
}

if ! start_ai "$image" || ! save_verified_image; then
  log "Deployment failed for $image." >&2
  AI_IMAGE="$image" "${compose[@]}" logs --tail 100 ai >&2 || true
  if [[ -n "$previous_image" && "$previous_image" != "$image" ]]; then
    if start_ai "$previous_image"; then
      echo "Restored previous AI image $previous_image." >&2
    else
      echo "Failed to restore previous AI image $previous_image." >&2
    fi
  fi
  exit 1
fi

log "Deployed $image."
