# SONiC advertised port speeds

On a port with negotiation enabled, compare `adv_speeds` with the speeds offered by the other end. A separate `speed` can remain in the saved configuration. For example, this port offers 10 and 25 Gbps even though its fixed speed is 100 Gbps.

```json
{
  "PORT": {
    "Ethernet0": {
      "autoneg": "on",
      "speed": "100000",
      "adv_speeds": "10000,25000"
    }
  }
}
```

With negotiation disabled, use the configured `speed`. The switch can retain a [dormant advertisement](../fixtures/captures/sonic/campaigns/sonic-port-rates-7/sonic-port-rates-dormant.json). Check which fields the installed release uses, particularly after upgrading from a version that used `speed` to advertise a rate.

The [SONiC negotiation design](https://github.com/sonic-net/SONiC/blob/master/doc/port_auto_neg/port-auto-negotiation-design.md) describes these fields. The [PORT model](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-port.yang) permits `all` on its own or distinct rates from 1 through 1,600,000 Mbps. The module determines which rates work.

| CONFIG_DB `adv_speeds` string | Rosetta `sonic-advertised-speeds` | OpenConfig with negotiation enabled |
|---|---|---|
| `"25000"` | `[25000]` | One 25G offer if there is no separate fixed speed |
| `"100000,25000,50000"` | `[100000,25000,50000]` | Keep the native list to preserve every offer |
| `"all"` | `["all"]` | Keep the explicit native selection |

Use [Rosetta’s native format](ethernet-controls.md#ethernet-speed-and-negotiation) when a single [OpenConfig speed](openconfig-ethernet.md) cannot preserve every field. Rosetta keeps the input order. It rejects duplicates, leading zeros, out-of-range numbers, empty entries and mixtures such as `all,10000`.

## Replay the virtual switch checks

The [seven cases](../lab/sonic/campaign-port-rates-7.json) use the [saved configurations](../fixtures/research/sonic.json) named `sonic-port-rates-*`. With the [verified image and a fresh lab cache](../lab/sonic/README.md), run the two commands from the repository root.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-port-rates-7.json
python3 lab/sonic/compare_campaign.py lab/sonic/campaign-port-rates-7.json
```

All [seven saved results](../fixtures/captures/sonic/campaigns/sonic-port-rates-7/manifest.json) matched in CONFIG_DB. The test cannot tell us what the port driver applied. Compare the local and remote advertised rates and check the negotiated result on physical switches.
