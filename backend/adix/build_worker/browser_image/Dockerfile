ARG BASE_IMAGE
FROM ${BASE_IMAGE}
LABEL org.adix.worker.protocol="browser-template-v1"
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ADIX_PUBLIC_PROBE_IMAGE=1
COPY --chmod=0555 browser_contracts.py source_contracts.py browser_probes.py templates.json seccomp.json requirements.txt runtime.lock.json /opt/adix-browser/
COPY --chmod=0555 wheels/ /opt/wheels/
RUN python3 -I -m pip install --no-index --no-cache-dir --require-hashes --find-links=/opt/wheels -r /opt/adix-browser/requirements.txt
COPY --chmod=0555 browser_worker.py /usr/local/bin/adex-worker
USER 65532:65532
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/adex-worker"]
CMD []
