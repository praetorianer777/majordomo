FROM python:3.13-slim
ARG BUILD_VERSION
# The add-on is built from this folder alone, so the package comes from the
# release tag that matches the add-on version.
RUN pip install --no-cache-dir \
    "https://github.com/praetorianer777/majordomo/archive/refs/tags/v${BUILD_VERSION}.tar.gz"
CMD ["majordomo", "--addon-options", "/data/options.json"]
