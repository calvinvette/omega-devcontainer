FROM docker.io/library/debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
ENV LANG=C.UTF-8 LC_ALL=C.UTF-8 NVM_DIR=/opt/nvm \
    PATH=/opt/nvm/versions/node/v26.15.1/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/opt/omega/tools/node_modules/.bin
COPY image/packages /opt/omega/packages
RUN bash /opt/omega/packages
COPY image/install /opt/omega/install
RUN bash /opt/omega/install runtimes
COPY image/package*.json /opt/omega/tools/
RUN bash /opt/omega/install agents
RUN bash /opt/omega/install plugins
COPY image/config/ /opt/omega/config/
COPY image/bin/ /usr/local/bin/
RUN bash /opt/omega/install user
USER vscode
WORKDIR /home/vscode
CMD ["sleep", "infinity"]
