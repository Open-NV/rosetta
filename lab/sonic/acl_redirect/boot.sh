#!/bin/bash
# Private VS guest only. Host connections and TAP devices are unnecessary.
set -eu
for n in 0 1 2 3 4; do
  ip link add "eth$n" type dummy
  ip link set "eth$n" address "02:00:00:00:00:0$n" up
done
cd "/usr/share/sonic/device/$PLATFORM/$HWSKU"
grep -qx 'SAI_VS_HOSTIF_USE_TAP_DEVICE=true' sai.profile
sed -i 's/^SAI_VS_HOSTIF_USE_TAP_DEVICE=true$/SAI_VS_HOSTIF_USE_TAP_DEVICE=false/' sai.profile
cd /
exec timeout -k 5s 350s /usr/local/bin/supervisord
