#!/bin/bash
set -e
cd "$(dirname "$0")"
source .env

f=Verlog_original
USER=${CHTC_USER}
HOSTNAME="ap2001.chtc.wisc.edu"

# Archive folder Verlog_original from its parent (same layout as Verlog/chtc/transfer_to_chtc.sh).
REPO_ROOT="$(cd .. && pwd)"
cd "$(dirname "$REPO_ROOT")"

echo "Establishing SSH connection..."
ssh -o ControlMaster=auto -o ControlPath=~/.ssh/control-%r@%h:%p -o ControlPersist=10m -fN ${USER}@${HOSTNAME}

tar --exclude='.git' \
    --exclude='.idea' \
    --no-xattrs \
    -czvf ${f}.tar.gz ${f}

if [ -d "BALROG" ]; then
    echo "Packaging BALROG..."
    tar --exclude='.git' --no-xattrs -czvf BALROG.tar.gz BALROG
fi

echo "============================================"
echo "1. Transferring tarballs to CHTC Staging..."
echo "============================================"
scp -o ControlPath=~/.ssh/control-%r@%h:%p ${f}.tar.gz ${USER}@${HOSTNAME}:/staging/${USER}/
if [ -f "BALROG.tar.gz" ]; then
    scp -o ControlPath=~/.ssh/control-%r@%h:%p BALROG.tar.gz ${USER}@${HOSTNAME}:/staging/${USER}/
fi

echo "============================================"
echo "2. Syncing chtc folder and .env to CHTC Home directory..."
echo "============================================"
rsync -avz -e "ssh -o ControlPath=~/.ssh/control-%r@%h:%p" ${f}/chtc ${USER}@${HOSTNAME}:~/${f}/
# condor_submit resolves ../../.env from job initial_dir — place .env at repo root on CHTC.
if [ -f "${f}/chtc/.env" ]; then
    scp -o ControlPath=~/.ssh/control-%r@%h:%p "${f}/chtc/.env" "${USER}@${HOSTNAME}:~/${f}/.env"
fi

rm ${f}.tar.gz
rm -f BALROG.tar.gz

ssh -O exit -o ControlPath=~/.ssh/control-%r@%h:%p ${USER}@${HOSTNAME} 2>/dev/null || true

echo "Transferred at $(date '+%Y-%m-%d %H:%M:%S'). Done!"
echo "Next: upload data.tar.gz to /home/${USER}/ on the submit node, then condor_submit from ~/Verlog_original/chtc/"
