# Containerfile — ambiente reprodutível para o pipeline NBC
# Base: Debian 13.8 (Trixie) slim, com digest fixo.
FROM debian:13.8-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

# Variáveis que afetam a saída das ferramentas (locale, timezone, timestamps).
ENV LC_ALL=C \
    LANG=C \
    TZ=UTC \
    SOURCE_DATE_EPOCH=0 \
    PYTHONHASHSEED=0

# Dependências do sistema.
# - libreoffice-writer-nogui: conversor .doc → .docx sem GUI
# - pandoc: conversor .docx → HTML
# - python3 + python3-venv: execução do pipeline (venv resolve PEP 668)
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-venv \
    pandoc=3.1.11.1+ds-2 \
    libreoffice-writer-nogui=4:26.8.3.1-0+deb13u1 \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work

# Virtualenv dentro do container, em /opt/venv.
# Fica fora de /work pra não poluir o volume montado do host.
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Dependências Python (instaladas no venv, não no Python do sistema).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt