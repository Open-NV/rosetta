CHANGELOG
=========

OpenNV Rosetta development
--------------------------

- Preserve named, private and VRF-scoped AAA endpoints and ordered server
  groups. Reparse original IOS XR RADIUS configurations before editing
  address-only models. The older shape did not preserve the member scope.
- Add untagged Nexus RIPv2 extranet comparisons. Keep Ethernet WAN handoffs
  and reject unsupported legacy media, including alternate interface spellings.
- Compare managed IOS XE firewall HA peers against an optional independent
  RII and tracker inventory. Add managed service-side MACsec policy and
  attachment checks, IOS XR ICCP and mLACP pairs, and EOS heartbeat checks.
- Model selected supervisor, StackWise Virtual and power settings. Keep XR
  admin slice power controls in a separate offline API. Preserve XR gRPC
  authentication, file mirror buffers, and EOS control VLAN isolation.
- Preserve explicit boot settings, Cisco 8000 Bootz server and management
  context, and literal IOS XR configuration groups. Keep autonomous XE
  OSPF path counts separate from managed SD-WAN traffic hashing.
- Keep offline cases, device readback, protocol exchange and forwarding
  evidence separate. This development version is unqualified for broad rollout.

NTC Rosetta history
-------------------

0.2.0
~~~~~

- Add management interface (fxp) as an ethernet interface #2
- Adding et, ae, and irb interfaces to junos #6
- Junos allow named vlan #8
- added support for ntc-yang-models #9
- expose paths so they can be consumed from the outside #12
- Use fork of openconfig models #13
- copy vendored files #15 
- Add yangson tutorial and junos config snippet #17
- load datamodels once and only once and only when/if needed #19

Thanks to:

- @benmcbenben
- @dbarrosop
- @dgjustice

0.1.0
~~~~~

- first version
