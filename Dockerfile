FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    SAL_DISABLESKIA=1 \
    _JAVA_OPTIONS="-Xms32m -Xmx160m" \
    HOME=/tmp

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    default-jre-headless \
    libreoffice-writer \
    libreoffice-java-common \
    fonts-nanum \
    fonts-nanum-coding \
    fonts-noto-cjk \
    fonts-unfonts-core \
    python3 \
    python3-pip \
    python3-venv \
    && rm -rf /var/lib/apt/lists/*

# LibreOffice 한글(.hwp / .hwpx) 변환 확장(H2Orestart) 설치
RUN (curl -fL "https://github.com/ebandal/H2Orestart/releases/latest/download/H2Orestart.oxt" -o /tmp/H2Orestart.oxt \
    || curl -fL "https://github.com/ebandal/H2Orestart/releases/download/v0.8.1/H2Orestart.oxt" -o /tmp/H2Orestart.oxt) \
    && unopkg add --shared --suppress-license /tmp/H2Orestart.oxt \
    && rm -f /tmp/H2Orestart.oxt \
    && fc-cache -fv

WORKDIR /app

RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 10000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}"]
