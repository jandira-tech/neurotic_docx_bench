# Loopback HTTP client sidecar for service images that ship no shell or curl (Collabora CODE). It runs with
# --network container:<server> and so has no network of its own; it only talks to the server on localhost.
#   docker build -t ndb-curl:1 results/edition_2612/docker/curl
FROM alpine:edge
RUN apk add --no-cache curl
