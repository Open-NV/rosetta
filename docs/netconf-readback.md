# Offline NETCONF readback comparison

`rosetta check-netconf-read PLATFORM NATIVE --hello FILE --request FILE --reply FILE`
compares three saved, sanitized XML documents with the supplied native configuration.
It performs no NETCONF connection and never returns the captured XML or native values.
Each file is limited to 1 MiB. The checker refuses DTDs and disables entity expansion.

## Try the synthetic examples

The [sample documents](../fixtures/netconf/) are hand-built test inputs. Each example should return `"passed": true`. A value mismatch exits with status 1 and an invalid exchange exits with status 2.

```sh
cd fixtures/netconf
rosetta check-netconf-read eos eos.cfg --hello hello.xml --request request.xml --reply reply.xml
rosetta check-netconf-read sonic sonic.json --hello hello.xml --request sonic-request.xml --reply sonic-reply.xml
```

## What happened in the cEOS lab

The [isolated cEOS 4.35.8M run](../fixtures/captures/eos/netconf-read/observations.json) reached the SSH host key on loopback port 830. The probe received no NETCONF server hello within 25 seconds and sent no `get-config` request. In [a second instrumented check](../fixtures/captures/eos/netconf-read/ssh-trial-1.json) and [a longer repeat](../fixtures/captures/eos/netconf-read/ssh-trial-2.json), the SSH client confirmed authentication and subsystem acceptance. The server greeting still did not arrive within 25 or 95 seconds. Neither run could request interface data. The timeout alone cannot identify the cause.

The probe sends the client greeting as described by [RFC 6242](https://www.rfc-editor.org/rfc/rfc6242.html#section-3.1) and uses a [named EOS SSH transport](https://aristanetworks.github.io/openmgmt/configuration/netconf/). Check the API agent and its models on the target release before repeating this test.

To repeat the probe on a prepared [EOS lab](../lab/eos/README.md), run `bash lab/eos/run.sh netconf-read` from the repository root. It uses an ephemeral key inside the disposable guest. The saved result contains only fixed test fields and a status.

## What the checker verifies

The comparator accepts a valid server `<hello>` with a positive session ID and
NETCONF base 1.0 and/or 1.1 capability. It reports only boolean presence of base
1.0, base 1.1, candidate, rollback-on-error, validate, and writable-running.
An advertised capability still requires a separate test of the operation and its permissions. See [NETCONF operations](https://www.rfc-editor.org/rfc/rfc6241.html#section-7).

The request must be one `get-config` against `running` with a subtree selecting
one interface and supported leaves. The reply must correlate by `message-id`,
contain one matching interface and all selected values, and contain no RPC error.
OpenConfig interface description and enabled leaves are supported. SONiC uses
`sonic-port` / `PORT` / `PORT_LIST`, with description, admin_status, and speed
leaves as represented in the pinned CONFIG_DB `PORT` table model. Unknown,
missing, duplicate, malformed, or extra structure fails closed. Value differences
return a short issue code and leaf name only. Input or structure errors raise
`ConfigError` with sanitized diagnostics.

The SONiC leaf mapping follows the repository's pinned SONiC YANG source revision
recorded in [the SONiC path inventory](../opennv_rosetta/yang/sonic-paths.json). Rosetta parses CONFIG_DB before comparing the selected values. The [server startup tests](sonic-netconf.md) cover a different question.
