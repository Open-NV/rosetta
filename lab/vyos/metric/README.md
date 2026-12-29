# VyOS route-map metric variants

[The fixed plan](candidate.set) gives each metric its own unattached route map. The [VyOS route-map guide](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html) describes numeric values, signed changes and RTT operands. The plan covers zero, 75, 4294967295, both signs of 10, and all three RTT forms.

Check the command paths offline before starting the guest.

```sh
.venv/bin/python lab/vyos/metric/validate.py lab/vyos/metric/candidate.set
```

Run `./lab/vyos/run.sh metric` from the repository root with other network guests stopped. The runner builds its container, verifies the signed rolling ISO and prompts for the live console password. It runs one guest without external networking.

For each rule, the runner submits the metric before the permit action. If the CLI rejects the metric, it skips the action and continues. The sanitizer requires a clean starting namespace and eight ordered outcomes. After commit, each accepted pair must appear exactly once. Exported lines follow device order with quotes and whitespace normalized. A rejected variant remains visible in the results. No accepted pairs means collection fails.

The raw serial transcript stays in private scratch and is removed after successful sanitization. The result covers same-session readback. Route arithmetic, FRR programming, traffic, reboot persistence and the behavior of RTT on a live peer remain separate checks.
