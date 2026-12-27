# Cisco VoIP dial peers

Rosetta models a small outbound VoIP subset for IOS, autonomous IOS XE and managed IOS XE. The YANG tree keeps the source profile, dial-peer tags and codec class tags. Each codec preference has its own numeric rank. A peer that names a codec class needs the definition in the same candidate. The target renderer requires the original profile.

| Input | Stored intent | Limits |
|---|---|---|
| `dial-peer voice 7 voip` | Dial-peer tag 7 | VoIP tags 1 through 2147483647 |
| `destination-pattern 001..T` | Pattern as text, including leading zeros | Digits and dots, optional final T, up to 32 characters in this profile |
| `voice class codec 10` | Codec class 10 | Class 1 through 10000, explicit priorities 1 through 24 |
| `voice-class codec 10` | Peer references class 10 | One reference, no inline codec overrides |
| `session protocol sipv2` | Explicit SIPv2 | Optional target requires an IPv4 literal |

Autonomous profiles use a separate `session target ipv4:192.0.2.71` command. The managed profile uses the qualified combined form `session protocol sipv2 target ipv4:192.0.2.71`. The Manager CLI add-on renderer closes each mode. Validate that output in a compatible Manager preview with an isolated voice-capable edge.

The current codec subset includes G.711 A-law and μ-law, G.722-64, G.729r8 and iLBC without payload overrides. Empty stanzas, POTS, registration, media binding, inbound matching, credentials and expression syntax beyond this profile remain outside typed translation. The examples exercise configuration only. Use a closed call simulator to check matching, negotiated codec, one-way media, fallback, and failed registration without placing external calls.

See the [dial-peer tag reference](https://www.cisco.com/c/en/us/td/docs/ios/voice/command/reference/vr_book/vr_d1.html), [IOS CUBE guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/voice/cube_fund/configuration/15-mt/cube-fund-15-mt-book.pdf#page=79), [IOS XE codec classes](https://developer.cisco.com/docs/ios-xe-voip/voice-class-codec-configurations/), and [qualified Catalyst SD-WAN commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-voice-commands.html). [Regression cases](../tests/opennv/test_voice.py) exercise both target forms and malformed configurations.
