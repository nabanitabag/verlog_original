#!/bin/bash
set -e
cd "$(dirname "$0")"
source .env

results_dir=results/minihack
log_dir=results/minihack/logs

mkdir -p "${log_dir}"

condor_submit verlog_minihack.sub \
    results_dir="${results_dir}" \
    log_dir="${log_dir}" \
    chtc_user="${CHTC_USER}"
