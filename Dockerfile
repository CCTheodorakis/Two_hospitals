FROM python:3.12-slim

# libpq is needed by psycopg; build tools cover any package without a wheel
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && pip install --no-cache-dir notebook

EXPOSE 8888
CMD ["jupyter", "notebook", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root", "--NotebookApp.token=", "--NotebookApp.password="]
