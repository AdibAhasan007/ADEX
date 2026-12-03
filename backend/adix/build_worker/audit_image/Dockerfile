ARG BASE_IMAGE
FROM ${BASE_IMAGE}
LABEL org.adix.worker.protocol="source-audit-v1"
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ADIX_PUBLIC_PROBE_IMAGE=1
COPY --chmod=0555 source_contracts.py public_probes.py /usr/local/lib/adix-source-audit/
COPY --chmod=0555 audit_worker.py /usr/local/bin/adex-worker
USER 65532:65532
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/adex-worker"]
CMD []
