# The Firebase Auth emulator. It keeps users in memory, writes them to /data when it stops and reads them
# at the next start. So users and roles changed on the admin page stay (044).
FROM node:24-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends default-jre-headless \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g --no-audit --no-fund firebase-tools@15
# The emulator writes its log to the working folder.
WORKDIR /home/node
COPY firebase.json .
# A new volume takes over the owner of this folder.
RUN mkdir /data && chown node /data
USER node
CMD ["firebase", "emulators:start", "--only", "auth", "--project", "demo-claims", \
     "--import", "/data/users", "--export-on-exit", "/data/users"]
