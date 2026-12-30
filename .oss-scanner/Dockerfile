# OSS Scanner build image (https://github.com/anthropics/oss-scanner).
# The scanner builds this with the repository as the build context, then runs
# its audit offline, so every tool that the checks need is fetched here.
# The release that CI runs on, so the pinned tools find the same libraries.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
# bash, curl, git, python3, python3-yaml, shellcheck and unzip are used by the
# checks and their tests. The libraries and the font are what the pinned
# Chromium loads.
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates bash curl git python3 python3-yaml shellcheck unzip \
      fonts-dejavu-core libasound2t64 libatk-bridge2.0-0t64 libgbm1 libnss3 \
      libxcomposite1 libxdamage1 libxfixes3 libxkbcommon0 libxrandr2 \
    && rm -rf /var/lib/apt/lists/*

# scanner contract: the checkout lives inside the image, at /src
COPY . /src
WORKDIR /src

# Install the pinned tools through the same script as the quality gate. The
# cache is outside the home directory, so any user of the image finds it. The
# PWA has no build step: docs/ is served as-is (`./helpers/server.sh` serves it
# on port 8000).
ENV XDG_CACHE_HOME=/opt/cache
RUN set -eu; \
    for tool in $(python3 -c 'import json; print(*json.load(open("quality/tools.json")))'); do \
      quality/install_tool.sh "$tool"; \
    done
