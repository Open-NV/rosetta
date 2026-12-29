# Check PREF64 on a second Ethernet port

The probe listens on a second port of the **same guest**. Both virtual NICs
attach to a private QEMU hub. Neither port connects to a host interface.
The live ISO uses one vCPU and no persistent disk. The second port observes
frames passively and has no configured client application.

The [candidate](../pref64/candidate.set) assigns an IPv6 address to `eth0`,
sets the maximum RA interval and declares all six prefix lengths. Before
starting the guest, run the offline protocol and decoder checks.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_vyos_pref64*.py
```

With all other network OS labs stopped, run `bash lab/vyos/run.sh pref64-wire`
from the checkout root. The [VyOS runner](../README.md) checks the image and
signature. Follow its local console prompt.

1. Confirm the two synthetic NIC identities, absence of default routes and
   matching guest probe digest.
2. Bind a passive IPv6 socket to `eth1` before applying the candidate on
   `eth0`. Require successful commit and an exact set of candidate commands.
   The only removable baseline line is the empty `eth0` parent. An address
   child can replace this line. Compare all populated settings.
3. Wait for a single unsolicited advertisement from the expected sender.
   Check the multicast destination, IPv6 hop limit, ICMPv6 checksum, complete
   fixed header, option boundaries and each prefix. Require the exact six
   lifetimes in seconds. A later packet cannot fill a gap in an earlier one.
4. Compare the reconstructed readback and candidate as sets of commands.
   The readback preserves token quoting and uses candidate order. The host
   writes only recognized markers and validated fields. Raw frames and full
   running configurations stay out of the report.

A lifetime mismatch after a valid reception retains the observed values
and records a failure. A timeout records no lifetime evidence. A successful
run establishes receipt in this topology only. See the [remaining client and
translator checks](../../../docs/pref64.md#packet-and-translation-checks).
