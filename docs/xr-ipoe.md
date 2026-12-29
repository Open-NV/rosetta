# IOS XR IPoE dynamic templates

The [ASR 9000 subscriber guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/bng/configuration/guide/b-bng-cg-asr9000-26xx/establishing-subscriber-sessions.html) describes Ethernet subscriber templates under dynamic-template. Rosetta preserves template names, unnumbered IPv4 loopbacks, IPv6 enablement, receive-side source verification for each family and per-session accounting. Each template requires at least one configured family. An empty header, duplicate option or unmatched verification command fails closed.

The [BNG accounting reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/bng/command/reference/b-bng-cr-asr9k/b-bng-cr-asr9k_chapter_01.html) uses **minutes** for the periodic interval (1–65,535) and **seconds** for dual-stack delay (1–30). The combined form follows the subscriber guide. A delay alone and other subscriber types remain outside this projection.

The [examples](../fixtures/research/iosxr.json) cover IPv4, IPv6 and dual stack. Check the target release, DHCP classification, access policy, source interface and AAA service before deployment. Configuring a template does not attach it to a port or establish a session. Subscriber accounting lists are treated as external dependencies.
