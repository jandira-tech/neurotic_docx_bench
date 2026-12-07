# docxodus 17.1.0 (npm docxodus + @docxodus/export, the same lockfile as bin/docxodus-export-17.1.0) on Linux arm64.
# Why Docker: @docxodus/export always runs its pinned Chromium with the Chromium sandbox on (by design, no
# --no-sandbox), and that sandbox cannot start inside the macOS host sandbox the bomb lanes use. On Linux it can,
# given user namespaces; the lane adds only that to Docker's default seccomp profile (seccomp-userns.json).
# Chromium is Playwright 1.57.0's linux-arm64 build, installed by @playwright/browser-chromium's own postinstall.
# Fonts: the same --font-directory set the host lanes pass (Liberation, Carlito, Caladea, DejaVu, ...).
#   docker build --platform linux/arm64 --build-context fonts=$HOME/.cache/neurotic-docx-bench/docxodus-fonts \
#     -t ndb-docxodus:17.1.0 results/edition_2612/docker/docxodus
FROM node@sha256:5a593d74b632d1c6f816457477b6819760e13624455d587eef0fa418c8d0777b
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
WORKDIR /opt/docxodus
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund \
 && npx --no-install playwright-core install-deps chromium \
 && ls /opt/ms-playwright \
 && rm -rf /var/lib/apt/lists/* /root/.npm \
 && useradd -m -u 1000 -o conv
COPY --from=fonts / /opt/fonts/
RUN chmod -R a+rX /opt/fonts /opt/ms-playwright /opt/docxodus \
 && npm ls --depth=0 > /versions.txt && ls /opt/ms-playwright >> /versions.txt
USER conv
WORKDIR /home/conv
