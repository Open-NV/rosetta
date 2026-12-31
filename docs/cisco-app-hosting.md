# Cisco application hosting declarations

For classic IOS guest network, CPU allocation, login and recovery settings, see [IR800 application hosting](ios-ir800.md).

This model covers a deliberately small declaration layer for IOS XE, NX-OS, and IOS XR. It describes app IDs, selected virtual interface declarations, and IOS XR active/standby appmgr peer addresses. It does not represent app package installation, activation, start/stop, upgrades, container contents, or operational state.

## Modeled shapes

IOS XE accepts one or more `app-hosting appid NAME` declarations with a management vNIC at guest interface 0. An optional management guest address requires an explicit dotted subnet mask.

```text
app-hosting appid LAB-APP
 app-vnic management guest-interface 0
  guest-ipaddress 192.0.2.10 netmask 255.255.255.0
```

NX-OS requires `feature app-hosting` before the declarations. It accepts an app ID by itself, or one management vNIC at guest interface 0, or one bridge vNIC at guest interface 0 that references a declared bridge. Cisco documents both `app-vnic bridge` and `app-vnic gateway bridge`. The model preserves the `gateway` keyword only when it appears in the input. Both forms include a guest prefix and matching default gateway. Bridge IDs are 1 through 8. The bridge subnet must have at least two assignable host addresses, and its bridge address must be usable. An optional named bridge VRF is modeled except `management`, which Cisco documents as unsupported for this feature.

```text
feature app-hosting
app-hosting bridge 1
 ip address 192.0.2.1/24
 vrf member LAB-VRF
app-hosting appid LAB-APP
 app-vnic bridge 1 guest-interface 0
  guest-ipaddress 192.0.2.2/24
 app-default-gateway 192.0.2.1 guest-interface 0
```

Rosetta also preserves the explicit gateway keyword in this form.

```text
 app-vnic gateway bridge 1 guest-interface 0
```

IOS XR accepts active and standby peer addresses in one subnet. Prefix-length and address-plus-dotted-mask forms are accepted. Starting in IOS XR 24.4.1, an optional global appmgr container memory limit from 1 through 25 percent is accepted.

```text
appmgr
 peer active 192.0.2.1/30
 peer standby 192.0.2.2/30
appmgr resources containers limit memory 10
```

## Validation boundaries

Rosetta omits unset fields. It rejects duplicate IDs and addresses, unsupported interfaces, unknown bridges, invalid masks, mismatched gateway and guest subnets, empty appmgr headers and unsupported actions. Only guest interface 0 is modeled on IOS XE and NX-OS. Credentials and application lifecycle commands stay outside the model.

The examples use documentation-only IPv4 ranges. Rosetta checks the XR peer network for overlap with declared IPv4 interface networks. Check other management, guest and infrastructure allocations against external inventory. The IOS XE declaration needs a separate IOx service and a named NX-OS bridge VRF needs a matching VRF declaration. Both are reported as missing references when absent. Cisco advises selecting XR peer addresses that do not conflict with those networks.

## Catalyst 8000V readback

[Autonomous 17.18.5 trial](../lab/c8000v/README.md#management-interface-for-a-hosted-application) with the fixed application ID and management interface. An initial timeout left acceptance unknown. The retry returned to global configuration after the app ID without a recognized parser verdict. The management interface command was skipped. The runner could not verify the running configuration. Neither acceptance nor rejection was established. The runner sent no IOx enable, installation or start command.

## Vendor references

- Cisco IOS XE Programmability Command Reference, 17.9.x, [IOS XE Programmability Command Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/179/b_179_programmability_cr.pdf). The reference documents app IDs, management vNICs, and the guest IP plus dotted netmask form.
- Cisco Nexus 9000 NX-OS Programmability Guide, Release 10.7(x), [Application Hosting](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-application-hosting.html). It documents the feature, app IDs, bridge IDs, management and bridge vNICs, guest prefixes, gateways, one-vNIC limitation, and unsupported management VRF for the bridge.
- Cisco NCS 5500 IOS XR Application Hosting Configuration Guide, [NCS 5500 Application Hosting](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/app-hosting/b-application-hosting-configuration-guide-ncs5500.pdf). It documents active/standby peer addressing and the 24.4.1 memory percentage limit. Address forms and memory limits remain platform/release scoped to the cited guide.
