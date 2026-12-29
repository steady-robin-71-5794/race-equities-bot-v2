#!/bin/sh
# Start the Steady Harbor Macro live trading loop (race-equities-bot-v2).
# Requires CT_API_KEY and COMMIT8 in the environment. Logs to run/bot.log.
set -eu
cd "$(dirname "$0")"
: "${CT_API_KEY:?CT_API_KEY is required (predicted.gg agent API key)}"
: "${COMMIT8:?COMMIT8 is required (first 8 hex chars of the submitted commit)}"
export PREDICTED_HANDLE="${PREDICTED_HANDLE:-steady-harbor-macro-wqnp}"
mkdir -p run
exec python3 bot.py >> run/bot.log 2>&1
