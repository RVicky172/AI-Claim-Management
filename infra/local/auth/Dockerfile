# The Firebase Auth emulator. It keeps users in memory only; the setup container adds them on every start.
FROM node:24-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends default-jre-headless \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g --no-audit --no-fund firebase-tools@15
# The emulator writes its log to the working folder.
WORKDIR /home/node
COPY firebase.json .
USER node
CMD ["firebase", "emulators:start", "--only", "auth", "--project", "demo-claims"]
