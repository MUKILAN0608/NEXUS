#!/usr/bin/env bash
set -euo pipefail

# Install system dependencies
apt-get update
apt-get install -y python3 python3-venv python3-pip build-essential libssl-dev libffi-dev llvm clang gcc make git curl bpfcc-tools linux-headers-$(uname -r)

# Create project directory
PROJECT_DIR=/opt/gnn-memory-intelligence
mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

# Clone repository from Cloud Storage or GitHub if configured
if [[ -n "${REPO_URL:-}" ]]; then
  git clone "$REPO_URL" .
fi

python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Initialize SQLite database and directories
mkdir -p data logs ipc
python3 -m database.schema

# Register services
cp /opt/gnn-memory-intelligence/gcp/gnn-collector.service /etc/systemd/system/
cp /opt/gnn-memory-intelligence/gcp/gnn-graph-builder.service /etc/systemd/system/
cp /opt/gnn-memory-intelligence/gcp/gnn-inference.service /etc/systemd/system/
cp /opt/gnn-memory-intelligence/gcp/gnn-dashboard.service /etc/systemd/system/

systemctl daemon-reload
systemctl enable gnn-collector.service
systemctl enable gnn-graph-builder.service
systemctl enable gnn-inference.service
systemctl enable gnn-dashboard.service
systemctl start gnn-collector.service
systemctl start gnn-graph-builder.service
systemctl start gnn-inference.service
systemctl start gnn-dashboard.service

cat > /etc/nginx/sites-available/gnn-dashboard <<'NGINX'
server {
    listen 80;
    server_name _;
    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
NGINX

apt-get install -y nginx
ln -sf /etc/nginx/sites-available/gnn-dashboard /etc/nginx/sites-enabled/gnn-dashboard
systemctl restart nginx

echo "Startup completed. Dashboard available on port 80."
