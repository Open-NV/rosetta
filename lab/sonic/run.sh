#!/usr/bin/env bash
set -euo pipefail

ARTIFACT_URL='https://sonic-build.azurewebsites.net/api/sonic/artifacts?branchName=master&platform=vs&target=target/docker-sonic-vs.gz'
ARTIFACT_NAME='docker-sonic-vs.gz'
LAB_NAME='opennv-rosetta-lab'
if [[ "${ROSETTA_BATCH_PROFILE:-}" == 'sonic' ]]; then LAB_NAME='opennv-rosetta-lab-sonic'; fi
CACHE_ROOT="${ROSETTA_CACHE_DIR:-${HOME}/Library/Caches/opennv-rosetta}"
ARTIFACT_PATH="${CACHE_ROOT}/${ARTIFACT_NAME}"
CHECKSUM_PATH="${ARTIFACT_PATH}.sha256"
IMAGE_PATH="${CACHE_ROOT}/sonic-image.ref"
CONTAINER_PATH="${CACHE_ROOT}/sonic-container.id"
CASE_ROOT="$CACHE_ROOT"
DOCKER_COMMAND_DEADLINE="${DOCKER_COMMAND_DEADLINE:-30}"
OWNED_CONTAINER_ID=''
OSPF_RENDER=0
OSPF_ARGS=()
RUN_TOKEN="$(date +%s)-$$-${RANDOM}"

usage() {
  cat <<'EOF'
Usage: lab/sonic/run.sh COMMAND

Commands:
  fetch    GET the upstream VS image into the user cache and record SHA-256
  inspect  verify cache SHA-256 and list the gzip tar members without execution
  load     load the cached archive into Docker and save its image reference
  start    create and start the named isolated container
  db-start start local Redis for CONFIG_DB probes
  apply ID clear CONFIG_DB, apply one fixture and compare every provided field
  probe [ID ...] create an isolated container, roundtrip fixtures, always clean up
  vxlan-schema DIR  validate fixed VXLAN cases against the VS image's installed models
  macsec-metadata  check four profile and port variants inside a fresh isolated database
  campaign [SPEC]  run the fixed offline-prepared additional-fixture campaign
  export-campaign  export verified campaign readbacks into a new capture subdirectory
  buffer-wred      run one fixed isolated buffer/WRED CONFIG_DB readback case
  export-buffer-wred  write a sanitized value-allowlisted result into the private cache
  status   show only the recorded, owned container ID
  cleanup  stop/remove only the recorded container ID after ownership verification
  help     print this help

Optional environment:
  ROSETTA_CACHE_DIR  Override the cache root (default ~/Library/Caches/opennv-rosetta)
  DOCKER_COMMAND_DEADLINE  Seconds per Docker CLI call (default 30)
  PROBE_DOCKER_DEADLINE  Seconds per Docker CLI call during probe (default 20)
  PROBE_CLEANUP_DEADLINE  Seconds allowed for owned-container cleanup (default 60)
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Required command not found: $1" >&2; exit 1; }
}

container_identity() {
  local cid="$1" expected_run="${2:-}" expected_state="${3:-}" values label name run state
  [[ "$cid" =~ ^[a-f0-9]{12,64}$ ]] || return 1
  # Read all ownership fields in one snapshot. Empty labels must never shift columns.
  values="$(docker_call inspect --format '{{ index .Config.Labels "opennv.rosetta.owner" }}|{{.Name}}|{{ index .Config.Labels "opennv.rosetta.run" }}|{{.State.Status}}' "$cid")" || return 1
  IFS='|' read -r label name run state <<< "$values"
  [[ "$label" == 'lab-sonic' && "$name" == "/${LAB_NAME}" ]] || return 1
  [[ -z "$expected_run" || "$run" == "$expected_run" ]] || return 1
  [[ -z "$expected_state" || "$state" == "$expected_state" ]]
}

verify_container_isolation() {
  local cid="$1" expected_run="$2" network ports binds mounts privileged cpus memory memory_swap
  container_identity "$cid" "$expected_run" || return 1
  network="$(docker_call inspect --format '{{.HostConfig.NetworkMode}}' "$cid")" || return 1
  ports="$(docker_call inspect --format '{{json .HostConfig.PortBindings}}' "$cid")" || return 1
  binds="$(docker_call inspect --format '{{json .HostConfig.Binds}}' "$cid")" || return 1
  mounts="$(docker_call inspect --format '{{json .Mounts}}' "$cid")" || return 1
  privileged="$(docker_call inspect --format '{{.HostConfig.Privileged}}' "$cid")" || return 1
  cpus="$(docker_call inspect --format '{{.HostConfig.NanoCpus}}' "$cid")" || return 1
  memory="$(docker_call inspect --format '{{.HostConfig.Memory}}' "$cid")" || return 1
  memory_swap="$(docker_call inspect --format '{{.HostConfig.MemorySwap}}' "$cid")" || return 1
  [[ "$network" == 'none' && ( "$ports" == 'null' || "$ports" == '{}' ) ]] || return 1
  [[ ( "$binds" == 'null' || "$binds" == '[]' ) && "$mounts" == '[]' ]] || return 1
  [[ "$privileged" == 'false' ]] || return 1
  [[ "$cpus" == '1000000000' && "$memory" == '3221225472' && "$memory_swap" == '3221225472' ]]
}

docker_call() {
  # Keep standard input available for streaming a fixture to docker exec.
  python3 -c '
import subprocess
import sys

seconds = float(sys.argv[1])
command = ["docker", *sys.argv[2:]]
try:
    completed = subprocess.run(command, check=False, timeout=seconds)
except subprocess.TimeoutExpired:
    print("Docker command exceeded its deadline.", file=sys.stderr)
    raise SystemExit(124)
raise SystemExit(completed.returncode)
' "$DOCKER_COMMAND_DEADLINE" "$@"
}

verify_cache() {
  [[ -f "$ARTIFACT_PATH" && -f "$CHECKSUM_PATH" ]] || {
    echo "Cached artifact or SHA-256 file is missing; run fetch first." >&2; exit 1;
  }
  local actual expected
  actual="$(shasum -a 256 "$ARTIFACT_PATH" | awk '{print $1}')"
  expected="$(awk 'NR == 1 {print $1}' "$CHECKSUM_PATH")"
  [[ "$actual" == "$expected" ]] || {
    echo "SHA-256 mismatch for $ARTIFACT_PATH" >&2; exit 1;
  }
  printf '%s  %s\n' "$actual" "$ARTIFACT_NAME"
}

fetch() {
  need_cmd curl
  need_cmd shasum
  mkdir -p "$CACHE_ROOT"
  if [[ -f "$ARTIFACT_PATH" && -f "$CHECKSUM_PATH" ]]; then
    verify_cache
    echo "Verified cached artifact: $ARTIFACT_PATH"
    return
  fi
  local temp_path temp_sum
  temp_path="$(mktemp "${CACHE_ROOT}/.${ARTIFACT_NAME}.XXXXXX")"
  temp_sum="${temp_path}.sha256"
  trap 'rm -f "$temp_path" "$temp_sum"' RETURN
  local http_status
  http_status="$(curl --silent --show-error --fail --location --retry 2 --output "$temp_path" --write-out '%{http_code}' "$ARTIFACT_URL")"
  [[ "$http_status" == '200' ]] || { echo "Expected HTTP 200, received $http_status" >&2; exit 1; }
  local digest
  digest="$(shasum -a 256 "$temp_path" | awk '{print $1}')"
  printf '%s  %s\n' "$digest" "$ARTIFACT_NAME" > "$temp_sum"
  mv "$temp_path" "$ARTIFACT_PATH"
  mv "$temp_sum" "$CHECKSUM_PATH"
  verify_cache
  echo "Fetched and cached artifact: $ARTIFACT_PATH"
}

inspect_archive() {
  need_cmd gzip
  need_cmd tar
  verify_cache
  gzip -t "$ARTIFACT_PATH"
  echo 'Archive members (inspection only):'
  local listing_path
  listing_path="${CACHE_ROOT}/sonic-archive-members.txt"
  gzip -dc "$ARTIFACT_PATH" | tar -tf - > "$listing_path"
  sed -n '1,80p' "$listing_path"
}

load_image() {
  need_cmd docker
  verify_cache
  local metadata expected_id tag_list image_ref existing_id existing_count=0 tag_count=0
  metadata="$(python3 - "$ARTIFACT_PATH" <<'PY_IMAGE_META'
import hashlib
import json
import sys
import tarfile

try:
    with tarfile.open(sys.argv[1], mode="r:gz") as archive:
        manifest = json.load(archive.extractfile("manifest.json"))
        if len(manifest)!=1:
            raise SystemExit("Expected a single VS image.")
        rows = []
        for image in manifest:
            config = archive.extractfile(image["Config"]).read()
            image_id = "sha256:" + hashlib.sha256(config).hexdigest()
            rows.append({"id": image_id, "tags": image.get("RepoTags") or []})
    print(json.dumps(rows))
except (OSError, KeyError, TypeError, ValueError, tarfile.TarError):
    raise SystemExit("Could not inspect cached image metadata.")
PY_IMAGE_META
  )" || { echo 'Could not inspect cached image metadata.' >&2; exit 1; }
  expected_id="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])[0]["id"])' "$metadata")"
  tag_list="$(python3 -c 'import json,sys; print("\n".join(json.loads(sys.argv[1])[0]["tags"]))' "$metadata")"
  if [[ -n "$tag_list" ]]; then
    local -a image_tags
    while IFS= read -r image_ref; do [[ -n "$image_ref" ]] && image_tags+=("$image_ref"); done <<< "$tag_list"
    for image_ref in "${image_tags[@]}"; do
      if existing_id="$(docker_call image inspect --format '{{.Id}}' "$image_ref" 2>/dev/null)"; then
        [[ "$existing_id" == "$expected_id" ]] || {
          echo 'Image tag already exists with a different image; refusing to overwrite it.' >&2
          exit 1
        }
        existing_count=$((existing_count + 1))
      fi
      tag_count=$((tag_count + 1))
    done
    if [[ "$existing_count" -eq "$tag_count" ]]; then
      printf '%s\n' "$expected_id" > "$IMAGE_PATH"
      echo 'Identical tagged image already present; skipped load.'
      return
    fi
  else
    if docker_call image inspect --format '{{.Id}}' "$expected_id" >/dev/null 2>&1; then
      printf '%s\n' "$expected_id" > "$IMAGE_PATH"
      echo 'Identical image already present by digest; skipped load.'
      return
    fi
  fi
  local load_output
  load_output="$(docker load --input "$ARTIFACT_PATH")"
  printf '%s\n' "$load_output"
  image_ref="$(printf '%s\n' "$load_output" | sed -nE 's/^Loaded image: (.+)$/\1/p' | tail -1)"
  if [[ -z "$image_ref" ]]; then
    image_ref="$(printf '%s\n' "$load_output" | sed -nE 's/^Loaded image ID: (.+)$/\1/p' | tail -1)"
  fi
  [[ -n "$image_ref" ]] || { echo 'Could not determine loaded image reference.' >&2; exit 1; }
  existing_id="$(docker_call image inspect --format '{{.Id}}' "$image_ref")" || {
    echo 'Loaded image reference could not be verified.' >&2
    exit 1
  }
  [[ "$existing_id" == "$expected_id" ]] || {
    echo 'Loaded image digest differs from the archive config; refusing to record it.' >&2
    exit 1
  }
  printf '%s\n' "$expected_id" > "$IMAGE_PATH"
}

start_container() {
  need_cmd docker
  [[ -f "$IMAGE_PATH" ]] || { echo 'Image reference missing; load the image first.' >&2; exit 1; }
  local conflict image_ref cid
  conflict="$(docker_call ps --all --filter "name=^/${LAB_NAME}$" --format '{{.ID}}')"
  [[ -z "$conflict" ]] || { echo "Container name conflict (${LAB_NAME}); refusing to reuse or remove it." >&2; exit 1; }
  image_ref="$(cat "$IMAGE_PATH")"
  [[ "$image_ref" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo 'Missing immutable image ID. Repeat the load step.' >&2; exit 1; }
  cid="$(docker_call create --pull never --name "$LAB_NAME" --label opennv.rosetta.owner=lab-sonic --label "opennv.rosetta.run=${RUN_TOKEN}" --network none --cpus 1 --memory 3g --memory-swap 3g "$image_ref")"
  OWNED_CONTAINER_ID="$cid"
  printf '%s\n' "$cid" > "$CONTAINER_PATH"
  if ! verify_container_isolation "$cid" "$RUN_TOKEN"; then
    echo 'Created container failed ownership or isolation checks; removing only this run ID.' >&2
    cleanup_owned_id "$cid" "$RUN_TOKEN" || true
    return 1
  fi
  if ! docker_call start "$cid"; then
    echo 'Could not start the owned container; removing only this run ID.' >&2
    cleanup_owned_id "$cid" "$RUN_TOKEN" || true
    return 1
  fi
  printf 'Started owned container ID: %s\n' "$cid"
}

start_command_cleanup() {
  local result=$?
  trap - EXIT INT TERM HUP QUIT
  DOCKER_COMMAND_DEADLINE="${PROBE_CLEANUP_DEADLINE:-60}"
  if [[ -n "$OWNED_CONTAINER_ID" ]]; then
    cleanup_owned_id "$OWNED_CONTAINER_ID" "$RUN_TOKEN" || {
      echo 'Start-command cleanup failed; the owned ID remains recorded.' >&2
      [[ "$result" -ne 0 ]] || result=1
    }
  fi
  exit "$result"
}

start_standalone() {
  trap start_command_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  trap 'exit 131' QUIT
  start_container
  trap - EXIT INT TERM HUP QUIT
}

require_running_container() {
  need_cmd docker
  local cid
  cid="$(owned_container_id running)" || return 1
  printf '%s\n' "$cid"
}

db_start() {
  local DOCKER_COMMAND_DEADLINE=10
  local cid attempt ready_deadline=$((SECONDS + ${SONIC_REDIS_READY_TIMEOUT:-30}))
  cid="$(require_running_container)"
  docker_call exec "$cid" bash -lc 'supervisorctl status redis-server | grep -q RUNNING || supervisorctl start redis-server'
  DOCKER_COMMAND_DEADLINE=3
  for attempt in {1..30}; do
    if (( SECONDS >= ready_deadline )); then break; fi
    if docker_call exec "$cid" redis-cli -s /var/run/redis/redis.sock -n 4 PING 2>/dev/null | grep -q PONG; then
      echo 'Redis CONFIG_DB is ready on the local socket (database 4).'
      return
    fi
    sleep 1
  done
  echo 'Redis CONFIG_DB did not become ready on the local socket.' >&2
  exit 1
}

apply_fixture() {
  local fixture_id="$1" cid payload readback_path result_path stage
  [[ -n "$fixture_id" ]] || { echo 'Specify a SONiC fixture ID.' >&2; exit 2; }
  [[ "$fixture_id" =~ ^sonic-[a-z0-9-]+$ ]] || { echo 'Invalid SONiC fixture ID.' >&2; return 2; }
  cid="$(require_running_container)" || return 1
  payload="${CASE_ROOT}/${fixture_id}.json"
  readback_path="${CASE_ROOT}/${fixture_id}.readback.json"
  result_path="${CASE_ROOT}/${fixture_id}.result.json"
  if ! python3 - "$fixture_id" "$payload" <<'PY_EXTRACT'
import json
import sys
from pathlib import Path
fixture_id, output_path = sys.argv[1:]
rows = json.loads(Path('fixtures/research/sonic.json').read_text())
row = next((item for item in rows if item['id'] == fixture_id), None)
if row is None:
    raise SystemExit(f'Unknown fixture ID: {fixture_id}')
config = json.loads(row['native'])
if any('macsec' in table.lower() for table in config):
    raise SystemExit('MACsec fixtures contain placeholders and are excluded from automated apply.')
Path(output_path).write_text(json.dumps(config, indent=2) + '\n')
print('Tables:', ', '.join(config))
PY_EXTRACT
  then
    write_case_failure "$fixture_id" "$result_path" fixture-extraction-failed
    return 1
  fi
  # Execute the same two stock cfggen commands in a single guest session.
  # Only JSON crosses stdin. The fixed command never interpolates fixture text.
  if DOCKER_COMMAND_DEADLINE="${PROBE_DOCKER_DEADLINE:-75}" docker_call exec -i "$cid" bash -c '
    set -eu
    umask 077
    payload=$(mktemp /tmp/rosetta-XXXXXXXX.json) || exit 41
    remove_payload() { rm -f -- "$payload"; }
    trap remove_payload EXIT
    cat > "$payload" || exit 41
    db=(redis-cli -s /var/run/redis/redis.sock -n 4)
    [[ "$("${db[@]}" FLUSHDB)" == OK ]] || exit 42
    [[ "$("${db[@]}" SET CONFIG_DB_INITIALIZED 1)" == OK ]] || exit 43
    timeout 30s sonic-cfggen -j "$payload" --write-to-db >&2 || exit 44
    timeout 30s sonic-cfggen -d --print-data || exit 45
  ' <"$payload" >"$readback_path"; then
    :
  else
    case "$?" in
      41) stage=fixture-stage-failed ;;
      42) stage=database-reset-failed ;;
      43) stage=database-init-marker-failed ;;
      44) stage=configgen-write-failed ;;
      45) stage=configgen-readback-failed ;;
      *) stage=guest-command-failed ;;
    esac
    write_case_failure "$fixture_id" "$result_path" "$stage"
    return 1
  fi
  if [[ "$OSPF_RENDER" == 1 ]] && grep -Fqx "$fixture_id" "$CASE_ROOT/ospf-ids"; then
    if ! docker_call exec "$cid" timeout 30s sonic-cfggen -d -T /tmp/ospfd -t /tmp/ospfd/ospfd.conf.j2 >"$CASE_ROOT/$fixture_id.ospf"; then
      touch "$CASE_ROOT/$fixture_id.error"
    fi
  fi
  python3 lab/sonic/verify_readback.py "$fixture_id" "$payload" "$readback_path" "$result_path"
}

write_case_failure() {
  local fixture_id="$1" result_path="$2" stage="$3"
  python3 - "$fixture_id" "$result_path" "$stage" <<'PY_FAILURE'
import json
import sys
from pathlib import Path
fixture_id, result_path, stage = sys.argv[1:]
Path(result_path).write_text(json.dumps({
    'fixture_id': fixture_id,
    'status': 'failed',
    'provided_fields': None,
    'issues': [stage],
    'comparison': 'not-reached',
}, indent=2) + '\n')
print(f'{fixture_id}: failed at {stage}; result saved.')
PY_FAILURE
}

owned_container_id() {
  [[ -s "$CONTAINER_PATH" ]] || { echo 'No recorded owned container ID.' >&2; exit 1; }
  local cid
  cid="$(cat "$CONTAINER_PATH")"
  local expected_run=''
  if [[ -n "$OWNED_CONTAINER_ID" ]]; then
    [[ "$OWNED_CONTAINER_ID" == "$cid" ]] || exit 1
    expected_run="$RUN_TOKEN"
  fi
  container_identity "$cid" "$expected_run" "${1:-}" || {
    echo 'Recorded container ownership or state check failed.' >&2
    exit 1
  }
  printf '%s\n' "$cid"
}

cleanup_owned_id() {
  local cid="$1" expected_run="${2:-}" running
  [[ -n "$cid" ]] || { echo 'Cleanup received no container ID.' >&2; return 1; }
  container_identity "$cid" "$expected_run" || {
    echo 'Cleanup ownership check failed; leaving the container untouched.' >&2
    return 1
  }
  running="$(docker_call inspect --format '{{.State.Running}}' "$cid" 2>/dev/null)" || return 1
  if [[ "$running" == 'true' ]]; then docker_call stop --time 20 "$cid" >/dev/null || return 1; fi
  docker_call rm "$cid" >/dev/null || return 1
  rm -f "$CONTAINER_PATH"
  [[ "$OWNED_CONTAINER_ID" != "$cid" ]] || OWNED_CONTAINER_ID=''
}

probe_cleanup() {
  local result=$?
  trap - EXIT INT TERM HUP QUIT
  DOCKER_COMMAND_DEADLINE="${PROBE_CLEANUP_DEADLINE:-60}"
  local cid="$OWNED_CONTAINER_ID"
  if [[ -z "$cid" ]]; then
    cid="$(docker_call ps --all --filter "name=^/${LAB_NAME}$" --filter 'label=opennv.rosetta.owner=lab-sonic' --filter "label=opennv.rosetta.run=${RUN_TOKEN}" --format '{{.ID}}' 2>/dev/null || true)"
  fi
  if [[ -n "$cid" ]] && ! cleanup_owned_id "$cid" "$RUN_TOKEN"; then
    echo 'Automatic cleanup failed; the recorded ID is retained for explicit cleanup.' >&2
    [[ "$result" -ne 0 ]] || result=1
  fi
  exit "$result"
}

probe() {
  local -a fixtures
  local fixture fixture_list fixture_count=0
  if [[ "$#" -eq 0 ]]; then
    fixture_list="$(python3 - <<'PY_SAFE_FIXTURES'
import json
from pathlib import Path
for row in json.loads(Path('fixtures/research/sonic.json').read_text()):
    config = json.loads(row['native'])
    if any('macsec' in table.lower() for table in config):
        continue
    print(row['id'])
PY_SAFE_FIXTURES
    )"
    [[ -n "$fixture_list" ]] || { echo 'No safe SONiC fixtures are available.' >&2; exit 2; }
    fixtures=( $fixture_list )
    fixture_count="$(printf '%s\n' "$fixture_list" | wc -l | tr -d ' ')"
  else
    for fixture in "$@"; do
      fixtures+=("$fixture")
      fixture_count=$((fixture_count + 1))
    done
  fi
  [[ "$fixture_count" -gt 0 ]] || { echo 'Specify at least one SONiC fixture ID.' >&2; exit 2; }
  for fixture in "${fixtures[@]}"; do
    [[ "$fixture" =~ ^sonic-[a-z0-9-]+$ ]] || { echo 'Invalid SONiC fixture ID.' >&2; exit 2; }
  done
  DOCKER_COMMAND_DEADLINE="${PROBE_DOCKER_DEADLINE:-20}"
  trap probe_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  trap 'exit 131' QUIT
  start_container
  db_start
  if [[ "$OSPF_RENDER" == 1 ]]; then
    docker_call cp "$CASE_ROOT/ospfd" "$(require_running_container):/tmp/ospfd"
  fi
  local failures=0
  local -a results=()
  for fixture in "${fixtures[@]}"; do
    if apply_fixture "$fixture"; then
      results+=("$fixture:passed")
    else
      results+=("$fixture:failed")
      failures=$((failures + 1))
    fi
  done
  python3 - "$CASE_ROOT" "${results[@]}" <<'PY_SUMMARY'
import json
import sys
from pathlib import Path
root = Path(sys.argv[1])
cases = []
for item in sys.argv[2:]:
    fixture_id, status = item.rsplit(':', 1)
    cases.append({'fixture_id': fixture_id, 'status': status,
                  'result_file': f'{fixture_id}.result.json'})
report = {'cases': cases, 'passed': sum(c['status'] == 'passed' for c in cases),
          'failed': sum(c['status'] == 'failed' for c in cases)}
(root / 'sonic-probe-summary.json').write_text(json.dumps(report, indent=2) + '\n')
print(f"Saved per-case reports and sonic-probe-summary.json ({report['passed']} passed, {report['failed']} failed).")
PY_SUMMARY
  if [[ "$OSPF_RENDER" == 1 ]]; then
    python3 lab/sonic/ospf_templates.py summarize "$CASE_ROOT" ${OSPF_ARGS[@]+"${OSPF_ARGS[@]}"} || return 1
  fi
  [[ "$failures" -eq 0 ]] || return 1
  echo 'Probe complete; EXIT trap will remove the owned container by ID.'
}

probe_macsec_metadata() {
  local actual_sha image_ref cid bitmap filename="$CACHE_ROOT/macsec-metadata-result.json"
  [[ ! -e "$filename" ]] || { echo 'This MACsec database result already exists.' >&2; return 1; }
  verify_cache >/dev/null
  actual_sha="$(shasum -a 256 "$ARTIFACT_PATH" | awk '{print $1}')"
  image_ref="$(cat "$IMAGE_PATH")"
  python3 - "$actual_sha" "$image_ref" <<'PY_VERIFY'
import sys, json
from pathlib import Path
plan = json.loads(Path('lab/sonic/campaign-nat-4.json').read_text())
if sys.argv[1:] != [plan["artifact_sha256"],plan["image_config_id"]]:
    raise SystemExit("Unexpected SONiC artifact or image ID.")
PY_VERIFY
  trap probe_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  trap 'exit 131' QUIT
  start_container
  db_start
  cid="$(require_running_container)"
  verify_container_isolation "$cid" "$RUN_TOKEN"
  docker_call cp lab/sonic/macsec/probe.py "$cid:/tmp/macsec-probe.py"
  DOCKER_COMMAND_DEADLINE=160
  bitmap="$(docker_call exec --env OPENNV_SONIC_DISPOSABLE=isolated-config-db "$cid" timeout 145s python3 /tmp/macsec-probe.py)"
  [[ "$bitmap" =~ ^[01]{4}$ ]] || { echo 'Unexpected database probe result.' >&2; return 1; }
  python3 lab/sonic/macsec/report.py "$filename" "$bitmap" "$actual_sha" "$image_ref"
}

run_vxlan_schema() {
  [[ "$#" == 1 && -n "$1" && ! -e "$1" ]] || { echo 'Provide a new private output directory.' >&2; return 2; }
  local work="$1" digest image cid
  umask 077
  mkdir -m 700 -- "$work"
  digest="$(verify_cache | awk '{print $1}')"
  image="$(cat "$IMAGE_PATH")"
  python3 -I lab/sonic/vxlan_cases.py "$work/cases.json" "$digest" "$image"
  trap probe_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  trap 'exit 131' QUIT
  start_container
  cid="$(require_running_container)"
  verify_container_isolation "$cid" "$RUN_TOKEN"
  docker_call cp lab/sonic/vxlan_schema.py "$cid:/tmp/vxlan_schema.py"
  docker_call cp "$work/cases.json" "$cid:/tmp/vxlan-cases.json"
  DOCKER_COMMAND_DEADLINE=240
  docker_call exec --env OPENNV_SONIC_DISPOSABLE=isolated-config-db "$cid" timeout 210s python3 /tmp/vxlan_schema.py /tmp/vxlan-cases.json >"$work/schema.json"
  test -s "$work/schema.json"
}

run_campaign() {
  local spec="${1:-lab/sonic/campaign-extra-20.json}" actual_sha image_ref ids fixture campaign_id
  [[ "$#" -le 1 ]] || { echo 'campaign accepts at most one campaign spec.' >&2; return 2; }
  verify_cache >/dev/null
  [[ -s "$IMAGE_PATH" ]] || { echo 'Load the verified image before running a campaign.' >&2; return 1; }
  actual_sha="$(shasum -a 256 "$ARTIFACT_PATH" | awk '{print $1}')"
  image_ref="$(cat "$IMAGE_PATH")"
  campaign_id="$(python3 - "$spec" <<'PY_CAMPAIGN_ID'
import json
import re
import sys
from pathlib import Path
value = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')).get('campaign_id', '')
if not re.fullmatch(r'sonic-[a-z0-9-]+', value):
    raise SystemExit('Invalid campaign ID.')
print(value)
PY_CAMPAIGN_ID
  )" || return 1
  CASE_ROOT="${CACHE_ROOT}/campaigns/${campaign_id}"
  [[ ! -e "$CASE_ROOT" ]] || { echo 'Campaign cache directory exists; refusing to overwrite it.' >&2; return 1; }
  ids="$(python3 - "$spec" "$actual_sha" "$image_ref" "$CASE_ROOT" <<'PY_CAMPAIGN_PLAN'
import json
import re
import sys
from pathlib import Path

spec_path, actual_sha, image_ref, cache_root = sys.argv[1:]
spec = json.loads(Path(spec_path).read_text(encoding='utf-8'))
if spec.get('schema') != 'opennv-rosetta-sonic-campaign/v1':
    raise SystemExit('Unsupported campaign manifest.')
if spec.get('artifact_sha256') != actual_sha or spec.get('image_config_id') != image_ref:
    raise SystemExit('Cached artifact or loaded image does not match campaign provenance.')
ids = spec.get('source_fixture_ids')
if not isinstance(ids, list) or not ids or len(ids) != len(set(ids)):
    raise SystemExit('Campaign fixture list is invalid.')
rows = json.loads(Path('fixtures/research/sonic.json').read_text(encoding='utf-8'))
by_id = {row['id']: row for row in rows}
frozen = {case['case_id'] for case in json.loads(Path('fixtures/captures/sonic/manifest.json').read_text(encoding='utf-8'))['cases']}
for fixture_id in ids:
    if not re.fullmatch(r'sonic-[a-z0-9-]+', fixture_id) or fixture_id not in by_id:
        raise SystemExit('Campaign contains an unknown fixture ID.')
    payload = json.loads(by_id[fixture_id]['native'])
    if any('macsec' in str(table).lower() for table in payload):
        raise SystemExit('Campaign includes an excluded MACsec fixture.')
    if fixture_id in frozen:
        raise SystemExit('Campaign overlaps frozen captures.')
    cache = Path(cache_root)
    for suffix in ('.json', '.readback.json', '.result.json'):
        if (cache / f'{fixture_id}{suffix}').exists():
            raise SystemExit('Campaign cache output already exists; select a fresh ROSETTA_CACHE_DIR.')
print('\n'.join(ids))
PY_CAMPAIGN_PLAN
  )" || return 1
  [[ -n "$ids" ]] || { echo 'Campaign has no fixture IDs.' >&2; return 1; }
  mkdir -p "$CASE_ROOT"
  if [[ "$campaign_id" == sonic-frr-26 || "$campaign_id" == sonic-ospf-scope-8 || "$campaign_id" == sonic-ospf-portable-2 ]]; then
    if [[ "$campaign_id" == sonic-ospf-scope-8 ]]; then OSPF_ARGS=(--scope); fi
    if [[ "$campaign_id" == sonic-ospf-portable-2 ]]; then OSPF_ARGS=(--portable); fi
    OSPF_RENDER=1
    python3 lab/sonic/ospf_templates.py prepare "$CASE_ROOT" ${OSPF_ARGS[@]+"${OSPF_ARGS[@]}"}
  fi
  local -a campaign_ids=()
  while IFS= read -r fixture; do [[ -n "$fixture" ]] && campaign_ids+=("$fixture"); done <<< "$ids"
  echo "Running campaign from $spec with ${#campaign_ids[@]} fixed fixture IDs."
  probe "${campaign_ids[@]}"
}

export_campaign() {
  local spec="${1:-lab/sonic/campaign-extra-20.json}" campaign_id cache output
  campaign_id="$(python3 - "$spec" <<'PY_CAMPAIGN_EXPORT_ID'
import json
import sys
from pathlib import Path
print(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))['campaign_id'])
PY_CAMPAIGN_EXPORT_ID
  )" || return 1
  cache="${CACHE_ROOT}/campaigns/${campaign_id}"
  output="${2:-fixtures/captures/sonic/campaigns/${campaign_id}}"
  [[ "$#" -le 2 ]] || { echo 'export-campaign accepts a spec and optional output directory.' >&2; return 2; }
  python3 lab/sonic/export_campaign.py "$spec" "$cache" "$output"
}

run_buffer_wred() {
  [[ "$#" == 0 ]] || { echo 'buffer-wred takes no arguments.' >&2; return 2; }
  verify_cache >/dev/null
  [[ -s "$IMAGE_PATH" ]] || { echo 'Load the verified image before this trial.' >&2; return 1; }
  local actual_sha image_ref
  actual_sha="$(shasum -a 256 "$ARTIFACT_PATH" | awk '{print $1}')"
  image_ref="$(cat "$IMAGE_PATH")"
  CASE_ROOT="${CACHE_ROOT}/campaigns/sonic-buffer-wred-v1"
  [[ ! -e "$CASE_ROOT" ]] || { echo 'Buffer/WRED cache exists; refusing to overwrite it.' >&2; return 1; }
  python3 lab/sonic/buffer_wred.py prepare "$actual_sha" "$image_ref" "$CASE_ROOT"
  DOCKER_COMMAND_DEADLINE="${PROBE_DOCKER_DEADLINE:-20}"
  trap probe_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  trap 'exit 131' QUIT
  start_container
  db_start
  local cid
  cid="$(require_running_container)"
  verify_container_isolation "$cid" "$RUN_TOKEN" || { echo 'Container isolation check failed.' >&2; return 1; }
  python3 lab/sonic/buffer_wred.py roundtrip "$cid" "$RUN_TOKEN" "$CASE_ROOT/sonic-buffer-wred-v1.json" "$CASE_ROOT/sonic-buffer-wred-v1.readback.json" "$CASE_ROOT/sonic-buffer-wred-v1.result.json"
  echo 'Buffer/WRED CONFIG_DB readback finished; EXIT trap will remove the owned container.'
}

export_buffer_wred() {
  [[ "$#" == 0 ]] || { echo 'export-buffer-wred takes no arguments.' >&2; return 2; }
  need_cmd docker
  local conflict
  conflict="$(docker_call ps --all --filter "name=^/${LAB_NAME}$" --format '{{.ID}}')"
  [[ -z "$conflict" ]] || { echo 'The lab container name is still present; refusing export.' >&2; return 1; }
  local case_root="${CACHE_ROOT}/campaigns/sonic-buffer-wred-v1"
  python3 lab/sonic/buffer_wred.py capture "$case_root" "$case_root/sanitized-capture.json"
}

command_name="${1:-help}"
case "$command_name" in
  fetch) fetch ;;
  inspect) inspect_archive ;;
  load) load_image ;;
  start) start_standalone ;;
  db-start) db_start ;;
  apply) shift; apply_fixture "${1:-}" ;;
  probe) shift; probe "$@" ;;
  macsec-metadata) [[ "$#" == 1 ]] || exit 2; probe_macsec_metadata ;;
  vxlan-schema) shift; run_vxlan_schema "$@" ;;
  campaign) shift; run_campaign "$@" ;;
  export-campaign) shift; export_campaign "$@" ;;
  buffer-wred) shift; run_buffer_wred "$@" ;;
  export-buffer-wred) shift; export_buffer_wred "$@" ;;
  status)
    need_cmd docker
    cid="$(owned_container_id)"
    docker_call inspect --format 'ID={{.Id}} State={{.State.Status}} Name={{.Name}}' "$cid"
    ;;
  cleanup)
    need_cmd docker
    cid="$(owned_container_id)"
    cleanup_owned_id "$cid"
    rm -f "$CONTAINER_PATH"
    ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
