#!/bin/bash
# One bomb case inside an OrbStack Linux machine (isolated, no host mounts). vm.py passes this file's text as
#   orb -m <machine> bash -c "<this file>" vm_case WALL_S MEM_BYTES OUT_REL ARGV...
# so nothing of the harness is stored in the machine between cases.
# stdin: a tar holding input/document.docx [input/partner.docx] and sink.py (the bench's own, unchanged).
# stdout: a tar holding the output file (if any) and ev/ (exit, stdout, stderr, peak, oom, sink.jsonl, escapes).
# Guards, as in the Docker lanes: a fresh case folder; its own network namespace with only loopback, where sink.py
# listens on 47613 and 445; its own PID namespace whose processes all die with the case (--kill-child); a cgroup
# scope with MemoryMax=MEM_BYTES, no swap, TasksMax=512; `timeout` for the wall
# clock; RLIMIT_FSIZE 512 MiB per file; an empty environment (no SSH agent socket, no proxies). Afterwards every
# file written since the start under $HOME, /tmp, /var/tmp and /dev/shm, outside the case folder, is listed.
set -u
wall=$1 mem=$2 out_rel=$3; shift 3
case_dir=$(mktemp -d /tmp/ndb-case.XXXXXX) || exit 97
trap 'rm -rf "$case_dir"' EXIT
mkdir -p "$case_dir/ev" "$case_dir/out" "$case_dir/home"
tar -C "$case_dir" -xf - || exit 98
chmod a-w "$case_dir"/input/*
touch "$case_dir/ev/stamp"
unit="ndb-$(basename "$case_dir" | tr -c 'a-zA-Z0-9\n' -)"
systemd-run --user --scope --quiet --unit="$unit" -p MemoryMax="$mem" -p MemorySwapMax=0 -p TasksMax=512 \
  env -i PATH="$HOME/ndb/node/bin:/usr/local/bin:/usr/bin:/bin" HOME="$case_dir/home" TMPDIR="$case_dir/home" \
      XDG_CACHE_HOME="$case_dir/home" PLAYWRIGHT_BROWSERS_PATH="$HOME/ndb/ms-playwright" LANG=C.UTF-8 \
      CASE="$case_dir" WALL="$wall" RUN_UID="$(id -u)" RUN_GID="$(id -g)" \
  unshare -r -n -p -f --mount-proc --kill-child bash -c '
    cd "$CASE"
    ip link set lo up
    python3 -I sink.py 47613 445 > ev/sink.jsonl 2>/dev/null &
    sink=$!
    for _ in $(seq 50); do grep -q ready ev/sink.jsonl 2>/dev/null && break; sleep 0.1; done
    # The tool runs as the ordinary user again (one more user namespace), not as namespace root: Chromium refuses root.
    (ulimit -f 1048576; exec unshare -U --map-user="$RUN_UID" --map-group="$RUN_GID" timeout -k 5 "$WALL" "$@") \
      > ev/stdout 2> ev/stderr
    echo $? > ev/exit
    cg=$(cut -d: -f3 /proc/self/cgroup)
    cat "/sys/fs/cgroup$cg/memory.peak" > ev/peak 2>/dev/null
    grep -E "^oom_kill " "/sys/fs/cgroup$cg/memory.events" > ev/oom 2>/dev/null
    kill "$sink" 2>/dev/null
  ' worker "$@"
echo $? > "$case_dir/ev/scope_exit"
find "$HOME" /tmp /var/tmp /dev/shm -xdev -newer "$case_dir/ev/stamp" -type f -not -path "$case_dir/*" \
  -not -path "$HOME/.local/state/*" 2>/dev/null | head -200 > "$case_dir/ev/escapes"
rm -f "$case_dir/ev/stamp"
items=(ev)
[ -f "$case_dir/$out_rel" ] && [ ! -L "$case_dir/$out_rel" ] && items+=("$out_rel")
tar -C "$case_dir" -cf - "${items[@]}"
