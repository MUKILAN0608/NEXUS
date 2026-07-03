FROM python:3.13-slim

WORKDIR /app
COPY . /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    llvm \
    clang \
    libelf-dev \
    linux-headers-$(uname -r) \
    bpfcc-tools \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --upgrade pip
RUN python -m pip install -r requirements.txt

RUN python -m database.schema initialize_database ./data/memory_intelligence.db

EXPOSE 8501

CMD ["bash", "run.sh"]
