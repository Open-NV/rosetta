# SONiC VS buffer and WRED readback trial

This one-case trial checks whether a pinned SONiC VS image stores and reads back a synthetic CONFIG_DB set for buffer pools/profiles, ingress PG and egress queue bindings, one scheduler, one WRED profile, and a queue reference. It uses the existing SONiC runner's exact container-name collision check, owner/run labels, network isolation, resource caps, and cleanup by the current run's container ID.

The trial operates only in Redis CONFIG_DB database 4 through `/var/run/redis/redis.sock` inside the disposable guest. The runner checks for key collisions and stops if any input row already exists or the answer is inconclusive. It sets `CONFIG_DB_INITIALIZED=1`, writes one staged JSON file with `sonic-cfggen`, and compares every supplied field after `sonic-cfggen -d --print-data`. Calls have deadlines. Any extra rows or fields are allowed. Missing or changed supplied fields produce a sanitized issue path without copying the observed value into the result.

The input uses small synthetic values, a dynamic ingress pool and static egress pool, one Ethernet port, and documentation-only names. It does not configure cable lengths or dynamic profile lookup. No traffic, service convergence, ASIC programming, buffer allocation, scheduler behavior, PFC reaction, WRED drop probability, or ECN marking is tested. A successful readback proves only CONFIG_DB persistence on the pinned VS image.

## Run after the exclusive guest slot is available

```sh
bash lab/sonic/run.sh buffer-wred
bash lab/sonic/run.sh export-buffer-wred
```

The artifact and image identity are pinned by `buffer-wred-plan.json`. The run refuses an existing private cache directory and does not overwrite previous evidence. It starts one container and removes only its verified owned ID on normal exit, errors, or handled signals. If the artifact or image differs from the fixed plan, the command exits before creating a container.

The cache is outside the repository at `~/Library/Caches/opennv-rosetta/campaigns/sonic-buffer-wred-v1/`. `sonic-buffer-wred-v1.readback.json` keeps only exact field matches in that cache. Any unequal or absent value leaves a gap. `export-buffer-wred` emits `sanitized-capture.json` in the same directory, retaining only the synthetic rows and supplied fields. No capture is claimed until the command has actually run and the cleanup result has been checked.
