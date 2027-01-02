#!/bin/sh
set -eu
umask 077
minisign -Vm /inputs/live.iso -x /inputs/live.iso.minisig \
    -P 'RWSIhkR/dkM2DSaBRniv/bbbAf8hmDqdbOEmgXkf1RxRoxzodgKcDyGq' >/dev/null
case "$1" in
    commit_review) expected=0d3d5d765ef4c24bd5891a4ef524cee11b60cfa623aa265ff911bb3ce4ff5ed3 ;;
    access_review) expected=2bfe74c2809ed92564266bb09cf843bce9d1747c574d691bd26e761d523f4320 ;;
    bgp_review) expected=4a814a2caec75b251179b962bd51dae73976f1ae93e081e79e33698f62c8e833 ;;
    icmp_review) expected=4ac9d5bfa943a1e20c937f0247c71d72a741be75e64d63569fb35af14f54f74b ;;
    acl_review) expected=2561fe4dbc145cfaac45ed65f76b2368c1e986c4e3816c3fd55845358431b47c ;;
    filter_review) expected=820663ac22ed3a8555ac99ab3567d58a0a792c11eb0e84dbe2e345a17f836303 ;;
    ntp_review) expected=c6934b77a0f24182ffd568f7f0e8dbcc47473db5da55bb53d244f81ac2e25bc1 ;;
    ntp_recovery) expected=c49cf2200c3f98596d9ef2b9bd67be3fea0ab9946669f1efeb0884399f895ab5 ;;
    *) exit 2 ;;
esac
sha256sum -c - <<CHECK
ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7  /inputs/live.iso
$expected  /inputs/candidate.set
CHECK
exec timeout --signal=TERM --kill-after=20s 22m expect -f /review/run.exp "$1"
