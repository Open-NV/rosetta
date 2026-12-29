# VyOS webproxy policy and IKEv2 remote access

The `vyos-edge-services` projection models a bounded subset of VyOS webproxy policy and certificate-based IKEv2 remote access. It is for offline parsing and review. It does not activate a proxy or VPN.

## Webproxy

Supported commands are `default-port`, `listen-address`, per-listener `port`, `disable-transparent`, `domain-block`, and `reply-block-mime`. The documented webproxy page shows the same listener, default port, and blocked-domain forms. A listener should be an internal/trusted address. The documentation warns against exposing this service to untrusted networks. This model does not enable TLS interception, configure authentication, or assert that a domain list is an adequate security policy. [VyOS webproxy documentation](https://docs.vyos.io/en/rolling/configuration/service/webproxy.html)

## Remote access

Supported commands declare IPv4 or IPv6 pool prefixes and optional same-family name servers, then bind one or both address families to an X.509 server-mode remote-access connection. The connection references existing CA and server certificate objects plus existing IKE and ESP groups. Certificate objects and keys are not represented here. The documented configuration uses IKEv2, external PKI objects, remote-access pools, and pool bindings. [VyOS IKEv2 remote-access documentation](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/remoteaccess_ipsec.html)

## Dual-stack example

The [research fixture](../fixtures/research/vyos.json) named `vyos-ikev2-client-and-server-certificates` uses synthetic addresses and external certificate references. The shorter `vyos-remote-access-ikev2-x509-ethernet` case leaves both groups external and the client authentication mode unspecified, which triggers additional review.

```text
set interfaces ethernet eth0 address '192.0.2.1/24'
set vpn ipsec ike-group RA-IKE key-exchange 'ikev2'
set vpn ipsec ike-group RA-IKE lifetime '7200'
set vpn ipsec ike-group RA-IKE proposal 10 encryption 'aes256'
set vpn ipsec ike-group RA-IKE proposal 10 hash 'sha256'
set vpn ipsec ike-group RA-IKE proposal 10 prf 'prfsha256'
set vpn ipsec ike-group RA-IKE proposal 10 dh-group '14'
set vpn ipsec esp-group RA-ESP mode 'tunnel'
set vpn ipsec esp-group RA-ESP lifetime '3600'
set vpn ipsec esp-group RA-ESP pfs 'dh-group14'
set vpn ipsec esp-group RA-ESP proposal 10 encryption 'aes256'
set vpn ipsec esp-group RA-ESP proposal 10 hash 'sha256'
set vpn ipsec remote-access pool RA-POOL-V4 prefix '198.51.100.0/24'
set vpn ipsec remote-access pool RA-POOL-V4 name-server '192.0.2.53'
set vpn ipsec remote-access pool RA-POOL-V6 prefix '2001:db8:100::/64'
set vpn ipsec remote-access pool RA-POOL-V6 name-server '2001:db8::53'
set vpn ipsec remote-access connection RA authentication local-id 'vpn.example.invalid'
set vpn ipsec remote-access connection RA authentication client-mode 'x509'
set vpn ipsec remote-access connection RA authentication server-mode 'x509'
set vpn ipsec remote-access connection RA authentication x509 ca-certificate 'lab-ca'
set vpn ipsec remote-access connection RA authentication x509 certificate 'lab-server'
set vpn ipsec remote-access connection RA esp-group 'RA-ESP'
set vpn ipsec remote-access connection RA ike-group 'RA-IKE'
set vpn ipsec remote-access connection RA local-address '192.0.2.1'
set vpn ipsec remote-access connection RA pool 'RA-POOL-V4'
set vpn ipsec remote-access connection RA pool 'RA-POOL-V6'
```

The example's group parameters are a conservative synthetic compatibility proposal. Confirm the target release and client capabilities. Rosetta checks the local address against configured interfaces, resolves the named IKEv2 and ESP groups and checks pool families and overlaps. The CA and server certificate remain unresolved external dependencies. No private key is stored or needed for replay.

## Boundaries

Passwords, passphrases, private keys, pre-shared keys, PPK identifiers, activation scripts, and unsupported webproxy or remote-access commands fail closed. L2TP is outside this model. The implementation accepts ordinary Ethernet interface context through the existing interface projection.

The local schema index is derived from VyOS `vyos-1x` revision `879ddc3b32f6bc39e50c897b29afe77f919a80dd`. Relevant pinned source definitions are [service_webproxy.xml.in](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/service_webproxy.xml.in) and [vpn_ipsec.xml.in](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/vpn_ipsec.xml.in). The model is deliberately smaller than those native definitions.
