#!/bin/zsh
if [ -f .env ]; then
    set -a
    source .env
    set +a
else
    echo "Error: .env file missing"
    exit 1
fi

USER=${CHTC_USER}
HOSTNAME="ap2001.chtc.wisc.edu"
ssh ${USER}@${HOSTNAME}
