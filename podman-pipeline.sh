#!/usr/bin/env bash
# podman-pipeline.sh — executa o pipeline dentro do container de reprodutibilidade
#
# Uso:
#   ./podman-pipeline.sh fetch
#   ./podman-pipeline.sh convert
#   ./podman-pipeline.sh build
#   ./podman-pipeline.sh verify
#   ./podman-pipeline.sh report
#
# Também aceita slugs e flags, como no pipeline.py:
#   ./podman-pipeline.sh build nbc-tg-25
#   ./podman-pipeline.sh build -y
#   ./podman-pipeline.sh convert nbc-tg-25
#
# Detecta mudanças no conteúdo de Containerfile ou requirements.txt (por hash)
# e pergunta se deve reconstruir a imagem.
set -euo pipefail

IMAGE="normas-contabeis:repro"
LABEL="projeto.hash-entrada"

hash_entrada() {
    sha256sum Containerfile requirements.txt | sha256sum | cut -d' ' -f1
}

precisa_construir() {
    if ! podman image exists "$IMAGE"; then
        return 0
    fi
    local atual armazenado
    atual=$(hash_entrada)
    armazenado=$(podman image inspect --format "{{index .Labels \"$LABEL\"}}" "$IMAGE" 2>/dev/null || true)
    if [ "$atual" != "$armazenado" ]; then
        return 0
    fi
    return 1
}

construir() {
    echo "Construindo imagem $IMAGE..."
    podman build \
        --label "$LABEL=$(hash_entrada)" \
        -t "$IMAGE" \
        -f Containerfile \
        .
}

if precisa_construir; then
    if podman image exists "$IMAGE"; then
        motivo="Mudanças detectadas em Containerfile ou requirements.txt."
    else
        motivo="Imagem $IMAGE não existe."
    fi
    echo "$motivo"
    read -rp "Construir a imagem agora? [s/N] " resp
    case "${resp,,}" in
        s|sim|y|yes) construir ;;
        *)
            if ! podman image exists "$IMAGE"; then
                echo "Sem imagem, o pipeline não pode rodar. Abortando."
                exit 1
            fi
            echo "Usando a imagem existente."
            ;;
    esac
fi

exec podman run --rm \
    -e PYTHONUNBUFFERED=1 \
    -v "$PWD":/work:Z \
    -w /work \
    "$IMAGE" \
    python pipeline.py "$@"