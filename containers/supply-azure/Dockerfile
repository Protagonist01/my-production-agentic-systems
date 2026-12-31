FROM ghcr.io/astral-sh/uv@sha256:fc93e9ecd7218e9ec8fba117af89348eef8fd2463c50c13347478769aaedd0ce AS uv
FROM python@sha256:b47659d21a60135f52f162f9a9234784dcef99bdbaf6cd57c8486bfd0eddb29d AS patched
# Keep the signed Alpine v3.25 packages above the image scan's fixed versions.
RUN apk add --no-cache --upgrade 'busybox>=1.38.0-r12' 'busybox-binsh>=1.38.0-r12' \
    'ssl_client>=1.38.0-r12' 'sqlite-libs>=3.54.1-r1'

FROM patched AS build
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
COPY harness/ harness/
COPY projects/ projects/
RUN UV_PYTHON_DOWNLOADS=never uv sync --locked --no-default-groups --package production-agent-supply-chain --extra web --extra workflow --no-editable

FROM patched
WORKDIR /app
# The serving process installs nothing. Exclude pip and its vendored libraries.
RUN python -m pip uninstall --yes pip && python -c "import ensurepip, pathlib, shutil; shutil.rmtree(pathlib.Path(ensurepip.__file__).parent)"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /app/.venv .venv/
COPY supply_azure.py supply_pool.py supply_cloud_store.py supply_agent.py supply_profiled_runtime.py supply_profiling.py ./
COPY supply_adaptive.py supply_reliability.py supply_reports.py supply_report_pilot.py supply_trust.py ./
COPY docs/data/supply-reports-v1.json docs/data/
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/app/.venv/bin/python", "-m", "supply_azure"]
CMD ["serve"]
