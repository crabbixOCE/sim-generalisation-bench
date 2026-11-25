FROM python:3.12.12-slim-bookworm
RUN pip install --no-cache-dir numpy==2.3.4 && mkdir /logs && chown 1000:1000 /logs
COPY simbench /opt/world/simbench
COPY worlds /opt/world/worlds
COPY experiments /opt/world/experiments
COPY world.py /opt/world/world.py
USER 1000:1000
WORKDIR /opt/world
CMD ["python", "/opt/world/world.py"]
