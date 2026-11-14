#!/usr/bin/env bash
# Local repaint service wrapper (DESIGN_P section 1).  RESEARCH-ONLY, loopback only.
#   tools/guess_repaint.sh start|stop|status [--fake identity|invert] [--inside-queue-job] [-- extra server flags]
# State: $GR_STATE_DIR (default runs/guess/repaint): server.pid, server.log, queue_paused_by_me (marker), requests.jsonl.
# A real start (no --fake, no --inside-queue-job) pauses the GPU queue (tools/gpuq.py pause) so no training starts beside the model;
# the supervisor resumes it when the server exits for ANY reason, but only when the marker says THIS wrapper paused it.
# `stop` signals only the pid in its own pidfile.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJ=/home/star/Projects/Afterframe
PY=$PROJ/.venv/bin/python
GPUQ="${GR_GPUQ:-$ROOT/tools/gpuq.py}"   # override only in tests (a stub queue)
STATE="${GR_STATE_DIR:-$ROOT/runs/guess/repaint}"
PORT="${GR_PORT:-5392}"
PIDF="$STATE/server.pid"; LOGF="$STATE/server.log"; MARK="$STATE/queue_paused_by_me"
cmd="${1:-}"; shift || true
FAKE=""; INSIDE=0; EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --fake) FAKE="$2"; shift 2;;
    --inside-queue-job) INSIDE=1; shift;;
    --) shift; EXTRA=("$@"); break;;
    *) echo "unknown argument: $1" >&2; exit 2;;
  esac
done
mkdir -p "$STATE"

alive() { [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF" 2>/dev/null)" 2>/dev/null; }
q_paused() { "$PY" "$GPUQ" status 2>/dev/null | grep -q '^PAUSED'; }
q_resume_if_mine() { if [ -f "$MARK" ]; then "$PY" "$GPUQ" resume >/dev/null 2>&1; rm -f "$MARK"; echo "queue resumed (it was paused by this wrapper)"; fi; }
health() { curl -s --max-time 3 "http://127.0.0.1:$PORT/health" 2>/dev/null; }

case "$cmd" in
start)
  if alive; then echo "already running (pid $(cat "$PIDF"), port $PORT)"; exit 1; fi
  rm -f "$PIDF"
  if [ -n "$FAKE" ]; then SPY="$PY"; ARGS=(--fake "$FAKE")
  else
    # shellcheck disable=SC1091
    . "$PROJ/runs/make/owner_tools/difix_env.sh"
    SPY="$DIFIX_PY -I"; ARGS=()
  fi
  if { [ -z "$FAKE" ] || [ "${GR_FORCE_PAUSE:-0}" = 1 ]; } && [ "$INSIDE" = 0 ]; then   # GR_FORCE_PAUSE: tests only
    if q_paused; then echo "queue was already paused by someone else; leaving it alone"
    else "$PY" "$GPUQ" pause >/dev/null && date +%s > "$MARK" && echo "queue paused (marker $MARK)"; fi
  fi
  # supervisor: runs the server, writes ITS pid, resumes the queue after it exits (stop, idle exit, crash)
  GR_ROOT="$ROOT" GR_PY="$SPY" GR_PIDF="$PIDF" GR_LOGF="$LOGF" GR_PORT="$PORT" GR_MARK="$MARK" GR_PQ="$PY" GR_GPUQ="$GPUQ" \
  GR_ARGS="$(printf '%s\n' "${ARGS[@]+"${ARGS[@]}"}" "${EXTRA[@]+"${EXTRA[@]}"}")" \
  setsid bash -c '
    mapfile -t A <<<"$GR_ARGS"; A=("${A[@]}"); [ "${A[0]-}" = "" ] && A=("${A[@]:1}")
    nice -n 10 $GR_PY "$GR_ROOT/tools/guess_repaint_server.py" --port "$GR_PORT" --log "$(dirname "$GR_PIDF")/requests.jsonl" "${A[@]}" >>"$GR_LOGF" 2>&1 &
    echo $! > "$GR_PIDF"
    wait $!; rc=$?
    echo "server exited rc=$rc" >>"$GR_LOGF"
    rm -f "$GR_PIDF"
    if [ -f "$GR_MARK" ]; then "$GR_PQ" "$GR_GPUQ" resume >/dev/null 2>&1; rm -f "$GR_MARK"; echo "queue resumed" >>"$GR_LOGF"; fi
  ' >/dev/null 2>&1 < /dev/null &
  for _ in $(seq 1 100); do [ -f "$PIDF" ] && break; sleep 0.1; done
  for _ in $(seq 1 100); do
    alive || { echo "server died at start; tail of $LOGF:"; tail -5 "$LOGF"; q_resume_if_mine; exit 1; }
    health | grep -q '"ok"' && { echo "started pid $(cat "$PIDF") port $PORT"; exit 0; }
    sleep 0.2
  done
  echo "server did not answer /health in 20 s (a real model may still be loading; see $LOGF)"; exit 0;;
stop)
  if alive; then
    pid="$(cat "$PIDF")"; kill -TERM "$pid"
    for _ in $(seq 1 100); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
    sleep 0.5
    echo "stopped pid $pid"
  else
    echo "not running"; rm -f "$PIDF"
  fi
  q_resume_if_mine;;
status)
  if alive; then
    echo "running pid $(cat "$PIDF") port $PORT"; echo "health: $(health)"
  else echo "not running"; fi
  if [ -f "$MARK" ]; then echo "holds the queue paused: yes (marker $MARK)"; else echo "holds the queue paused: no"; fi
  "$PY" "$GPUQ" status 2>/dev/null | grep '^PAUSED' || true;;
*) echo "usage: $0 start|stop|status [--fake identity|invert] [--inside-queue-job]" >&2; exit 2;;
esac
