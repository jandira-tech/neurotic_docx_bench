# jodconverter-cli 5.1.1 (GitHub release zip, sha256-checked) on Debian trixie's LibreOffice (26.8.3.1, the unoserver-3.7
# lane's packages and fonts plus fonts-noto-cjk, as gotenberg ships) and OpenJDK 21. Used as the README says:
#   bin/jodconverter-cli document.docx document.pdf
FROM debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      libreoffice-writer-nogui default-jre-headless unzip fonts-liberation fonts-dejavu fonts-crosextra-carlito fonts-crosextra-caladea fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:9def3e0b9dc0b1bfbde5fd4d1e09e02bf16b804b493a1986a716d6137a41fb46 \
    https://github.com/jodconverter/jodconverter/releases/download/v5.1.1/jodconverter-cli-5.1.1.zip /tmp/jod.zip
RUN unzip -q /tmp/jod.zip -d /opt && rm /tmp/jod.zip && ln -s /opt/jodconverter-cli-5.1.1/bin/jodconverter-cli /usr/local/bin/jodconverter-cli
WORKDIR /work
CMD ["sleep", "infinity"]
