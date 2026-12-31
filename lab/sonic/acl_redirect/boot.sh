#!/bin/bash
# Only the isolated guest sees these links. The peer ends stay in its namespace.
set -eu
test -z "$(ip route show)"
ip link add eth0 type dummy
ip link set eth0 address 02:00:00:00:00:00 up
cd "/usr/share/sonic/device/$PLATFORM/$HWSKU"
grep -qx 'SAI_VS_HOSTIF_USE_TAP_DEVICE=true' sai.profile
if [[ -c /dev/net/tun ]]; then
    for ((n=1; n<=32; n++)); do
        echo "link add eth$n type veth peer name peer$n"
        echo "link set eth$n up"
        echo "link set peer$n up"
    done | ip -batch -
else
    for n in 1 2 3 4; do
        ip link add "eth$n" type dummy
        ip link set "eth$n" address "02:00:00:00:00:0$n" up
    done
    sed -i 's/^SAI_VS_HOSTIF_USE_TAP_DEVICE=true$/SAI_VS_HOSTIF_USE_TAP_DEVICE=false/' sai.profile
fi
cd /
exec timeout -k 5s 350s /usr/local/bin/supervisord
