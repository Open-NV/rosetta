FROM python:3.12-slim
WORKDIR /app
COPY LICENSE NOTICE README.md pyproject.toml setup.cfg ./
COPY ntc_rosetta/ ntc_rosetta/
COPY opennv_rosetta/ opennv_rosetta/
RUN python -m pip install --no-cache-dir .
ENTRYPOINT ["rosetta"]
