# SONiC teamd and swss warm restart

The SONiC `WARM_RESTART` projection now covers the pinned BGP controls plus `teamd.teamsyncd_timer` and `swss.neighsyncd_timer`. The teamd timer range is 1–3600 seconds. The swss timer range is 1–9999 seconds. Timer fields are restricted to their corresponding module, and BGP EOIU remains BGP-only. Multiple module rows can be represented together.

The field names, enum scope and ranges follow the [pinned community `sonic-warm-restart.yang`](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-warm-restart.yang). These examples establish only typed CONFIG_DB shape and exact round-trip preservation. They do not establish that a target image enables warm restart for teamd or swss, or verify upgrade, neighbor recovery, convergence, or forwarding behavior. Qualify each module on the exact SONiC image and platform before deployment.
