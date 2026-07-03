# Installation Guide

1. Ensure Ubuntu 24.04 LTS with Python 3.
2. Clone repository and change to project root.
3. Run `bash setup.sh`.
4. Install system packages if needed:
   - `sudo apt update && sudo apt install -y python3 python3-venv python3-dev build-essential libssl-dev libffi-dev linux-headers-$(uname -r) llvm clang git`
   - `sudo apt install -y bpfcc-tools linux-headers-$(uname -r) linux-image-$(uname -r)`
5. Start services via `bash run.sh`.
