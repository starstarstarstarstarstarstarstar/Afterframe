#!/usr/bin/env bash
# Local repaint service wrapper (DESIGN_P section 1). RESEARCH-ONLY, loopback only.
#   tools/guess_repaint.sh start  [--max-seconds N] [--fake identity|invert] [--inside-queue-job] [-- extra server flags]
#   tools/guess_repaint.sh stop | status
# How the owner starts it: `bash tools/guess_repaint.sh start`. A real start SUBMITS THE SERVER AS A JOB OF THE GPU QUEUE
# (name guess_repaint_service, normal priority, timeout --max-seconds, default 14400), so the queue itself runs it one at a time
# with the trainings; if the card is busy it prints "queued behind another GPU job" and the server starts when the card is free.
# This wrapper never pauses or resumes the queue and keeps no pause marker. The server exits by itself after 30 idle minutes
# (that ends the job); `stop` cancels a pending job or, for a running one, sends SIGTERM to the server pid in server.pid after
# /proc/<pid>/cmdline shows it is guess_repaint_server.py (never any other process).
# `--fake` and `--inside-queue-job` start the server directly (no queue job); the K-S1 script uses `--inside-queue-job`.
# State folder $GR_STATE_DIR (default runs/guess/repaint): server.pid, job.id, server.log, requests.jsonl. Port $GR_PORT (5392).
# `__serve` is internal: the foreground server the queue job runs.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJ=/home/star/Projects/Afterframe
PY=$PROJ/.venv/bin/python
GPUQ="${GR_GPUQ:-$ROOT/tools/gpuq.py}"   # override only in tests (a stub queue)
STATE="${GR_STATE_DIR:-$ROOT/runs/guess/repaint}"
PORT="${GR_PORT:-5392}"
START_WAIT="${GR_START_WAIT:-90}"; QUEUED_GRACE="${GR_QUEUED_GRACE:-10}"
PIDF="$STATE/server.pid"; LOGF="$STATE/server.log"; JOBF="$STATE/job.id"
cmd="${1:-}"; shift || true
FAKE=""; INSIDE=0; MAXS=14400; EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --fake) FAKE="$2"; shift 2;;
    --inside-queue-job) INSIDE=1; shift;;
    --max-seconds) MAXS="$2"; shift 2;;
    --) shift; EXTRA=("$@"); break;;
    *) EXTRA+=("$1"); shift;;      # server flags pass through (used by __serve)
  esac
done
mkdir -p "$STATE"

is_server_pid() { # pid whose /proc cmdline really is our server
  local p="$1"; [[ "$p" =~ ^[0-9]+$ ]] && [ -r "/proc/$p/cmdline" ] && tr '\0' ' ' < "/proc/$p/cmdline" | grep -q 'guess_repaint_server\.py'
}
alive() { [ -f "$PIDF" ] && is_server_pid "$(cat "$PIDF" 2>/dev/null)"; }
health() { curl -s --max-time 3 "http://127.0.0.1:$PORT/health" 2>/dev/null; }
jobid() { [ -f "$JOBF" ] && tr -d ' \n' < "$JOBF"; }
# job state from the queue: pending / running / done / failed / "" (unknown)
jobstate() { local id; id="$(jobid)"; [ -n "$id" ] || return 0
  "$PY" "$GPUQ" status 2>/dev/null | awk -v id="$id" '$2==id {print $1; exit}'; }

case "$cmd" in
__serve)   # foreground server, run by the queue: exec so the queue's timeout / kill reaches the server itself
  # shellcheck disable=SC1091
  . "$PROJ/runs/make/owner_tools/difix_env.sh" 2>/dev/null || true
  if [ -n "$FAKE" ]; then SPY=("$PY"); EXTRA=(--fake "$FAKE" "${EXTRA[@]+"${EXTRA[@]}"}"); else SPY=($DIFIX_PY -I); fi
  echo $$ > "$PIDF"
  exec nice -n 10 "${SPY[@]}" "$ROOT/tools/guess_repaint_server.py" --port "$PORT" --log "$STATE/requests.jsonl" "${EXTRA[@]+"${EXTRA[@]}"}" >>"$LOGF" 2>&1;;
start)
  if alive; then
    if [ -n "$(jobid)" ] && [ "$(jobstate)" = running ]; then echo "running on port $PORT (job $(jobid))"; exit 0; fi
    echo "already running (pid $(cat "$PIDF"), port $PORT)"; exit 1
  fi
  st="$(jobstate)"
  if [ "$st" = pending ] || [ "$st" = running ]; then
    # a queued job whose server is already up counts as "running"; otherwise it is a second start
    if [ "$st" = running ] && alive; then :; else echo "already submitted (job $(jobid), $st); use stop first"; exit 1; fi
  fi
  rm -f "$PIDF"
  if [ -n "$FAKE" ] || [ "$INSIDE" = 1 ]; then
    rm -f "$JOBF"
    if [ -n "$FAKE" ]; then SPY="$PY"; ARGS=(--fake "$FAKE")
    else
      # shellcheck disable=SC1091
      . "$PROJ/runs/make/owner_tools/difix_env.sh"
      SPY="$DIFIX_PY -I"; ARGS=()
    fi
    # supervisor only removes the pidfile after the server exits (stop, idle exit, crash); it holds no queue state
    GR_ROOT="$ROOT" GR_PY="$SPY" GR_PIDF="$PIDF" GR_LOGF="$LOGF" GR_PORT="$PORT" \
    GR_ARGS="$(printf '%s\n' "${ARGS[@]+"${ARGS[@]}"}" "${EXTRA[@]+"${EXTRA[@]}"}")" \
    setsid bash -c '
      mapfile -t A <<<"$GR_ARGS"; A=("${A[@]}"); [ "${A[0]-}" = "" ] && A=("${A[@]:1}")
      nice -n 10 $GR_PY "$GR_ROOT/tools/guess_repaint_server.py" --port "$GR_PORT" --log "$(dirname "$GR_PIDF")/requests.jsonl" "${A[@]}" >>"$GR_LOGF" 2>&1 &
      echo $! > "$GR_PIDF"
      wait $!; rc=$?
      echo "server exited rc=$rc" >>"$GR_LOGF"
      rm -f "$GR_PIDF"
    ' >/dev/null 2>&1 < /dev/null &
    for _ in $(seq 1 100); do [ -f "$PIDF" ] && break; sleep 0.1; done
    for _ in $(seq 1 100); do
      alive || { echo "server died at start; tail of $LOGF:"; tail -5 "$LOGF"; exit 1; }
      health | grep -q '"ok"' && { echo "started pid $(cat "$PIDF") port $PORT"; exit 0; }
      sleep 0.2
    done
    echo "server did not answer /health in 20 s (a real model may still be loading; see $LOGF)"; exit 0
  fi
  # real start: one job in the GPU queue
  id="$("$PY" "$GPUQ" submit --name guess_repaint_service --timeout "$MAXS" --priority normal --cwd "$ROOT" -- \
        env "GR_STATE_DIR=$STATE" "GR_PORT=$PORT" bash "$ROOT/tools/guess_repaint.sh" __serve "${EXTRA[@]+"${EXTRA[@]}"}" | tail -1)"
  [ -n "$id" ] || { echo "submit to the GPU queue failed"; exit 1; }
  echo "$id" > "$JOBF"
  t0=$SECONDS
  while [ $((SECONDS - t0)) -lt "$START_WAIT" ]; do
    st="$(jobstate)"
    case "$st" in
      done|failed|"") echo "service job $id ended or vanished (state '${st:-unknown}'); tail of $LOGF:"; tail -8 "$LOGF" 2>/dev/null; rm -f "$JOBF"; exit 1;;
      running) alive && health | grep -q '"ok"' && { echo "running on port $PORT (job $id)"; exit 0; };;
      pending) if [ $((SECONDS - t0)) -ge "$QUEUED_GRACE" ]; then
                 echo "queued behind another GPU job (job $id): it starts when the card is free"; exit 0; fi;;
    esac
    sleep 0.5
  done
  st="$(jobstate)"
  if [ "$st" = running ]; then echo "running (job $id) but not answering /health yet (model loading?); see $LOGF"
  else echo "queued behind another GPU job (job $id): it starts when the card is free"; fi
  exit 0;;
stop)
  id="$(jobid)"; st="$(jobstate)"
  if [ -n "$id" ] && [ "$st" = pending ]; then
    "$PY" "$GPUQ" cancel "$id" >/dev/null 2>&1; rm -f "$JOBF"; echo "stopped: pending job $id cancelled"; exit 0
  fi
  if alive; then
    pid="$(cat "$PIDF")"; kill -TERM "$pid"
    for _ in $(seq 1 150); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
    rm -f "$PIDF" "$JOBF"; echo "stopped pid $pid"
  else
    [ -f "$PIDF" ] && echo "stale pidfile (pid $(cat "$PIDF") is not the repaint server): nothing signalled"
    rm -f "$PIDF" "$JOBF"; echo "not running"
  fi;;
status)
  st="$(jobstate)"; id="$(jobid)"
  if alive; then
    echo "running pid $(cat "$PIDF") port $PORT${id:+ (job $id)}"; echo "health: $(health)"
  elif [ "$st" = pending ]; then echo "queued (job $id): waits for the card"
  elif [ "$st" = running ]; then echo "starting (job $id running, server not yet listening); see $LOGF"
  else echo "stopped"; fi;;
*) echo "usage: $0 start|stop|status [--max-seconds N] [--fake identity|invert] [--inside-queue-job]" >&2; exit 2;;
esac
