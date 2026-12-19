# Calligra 26.08.3 (newest stable, invent.kde.org/office/calligra tag v26.08.3) as Alpine packages it
# (edge: calligra-26.08.3-r0, which carries calligraconverter and the DOCX import filter). Run with
# QT_QPA_PLATFORM=offscreen. Fonts: the bench's Linux-lane set (Liberation, Carlito, Caladea, DejaVu) plus Noto CJK; Alpine has no
# Caladea package, so it is copied from Debian's fonts-crosextra-caladea.
#   docker build --platform linux/arm64 -t ndb-calligra:26.08.3 results/edition_2612/docker/calligra
FROM debian@sha256:06889db0e48042b40d026b4505858812e4cb29f5cf7822189bb5be6522b4bee0 AS caladea
RUN apt-get update && apt-get install -y --no-install-recommends fonts-crosextra-caladea && rm -rf /var/lib/apt/lists/*

FROM alpine@sha256:2dea97a48e36f00d50cb2bb9dda99384da355affd1e2041e85dcf20321d9cc83
RUN apk add --no-cache calligra=26.08.3-r0 \
      fontconfig font-liberation font-carlito font-dejavu font-noto-cjk coreutils \
 && adduser -D -u 1000 conv
COPY --from=caladea /usr/share/fonts/truetype/crosextra/ /usr/share/fonts/caladea/
RUN fc-cache -f && apk info -v 2>/dev/null | grep -E '^(calligra|qt6-qtbase|font-)' > /versions.txt
ENV QT_QPA_PLATFORM=offscreen
USER conv
WORKDIR /home/conv
