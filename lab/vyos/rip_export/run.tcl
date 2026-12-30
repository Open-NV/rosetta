# Sourced by macsec/run.exp after the guest prints ROSETTA_STARTED.
# Persist only bounded masks, counters, stage labels and closed failure codes.
proc rip_export_readback {expected} {
    global out
    expect {
        -re {(^|\n)ROSETTA_RIP_EXPORT_READBACK_(24|25|WITHDRAW) ([0-9,-]{1,120})\r*\n} {
            set stage $expect_out(2,string)
            set masks $expect_out(3,string)
            if {$stage ne $expected} { puts $out "fail readback"; exit 1 }
            puts $out "readback $stage $masks"
            return
        }
        -re {(^|\n)ROSETTA_RIP_EXPORT FAIL (preflight|interfaces|default_route|namespace|configure|commit|readback|route_lookup|next_hop|peer_setup|peer_start|peer_output|peer_failed|unexpected_router_export|observation|positive_control|negative_control|withdrawal|cleanup|internal)\r*\n} {
            puts $out "fail $expect_out(2,string)"
            exit 1
        }
        timeout { puts $out "fail internal"; exit 124 }
        eof { puts $out "fail internal"; exit 1 }
    }
}

proc rip_export_observation {expected} {
    global out
    expect {
        -re {(^|\n)ROSETTA_RIP_EXPORT_OBSERVED_(24|25|WITHDRAWAL) ([0-9]{1,2}) ([0-9]{1,2}) ([0-9]{1,2}) ([0-9]{1,2})\r*\n} {
            set stage $expect_out(2,string)
            set good $expect_out(3,string)
            set absent $expect_out(4,string)
            set updates $expect_out(5,string)
            set poison $expect_out(6,string)
            if {$stage ne $expected || $updates < 3 || $absent != $updates ||
                $good > $updates || $poison > $updates ||
                ($stage eq "WITHDRAWAL" ? ($good != 0 || $poison < 1) : ($good < 1 || $poison != 0))} {
                puts $out "fail observation"
                exit 1
            }
            puts $out "observed $stage $good $absent $updates $poison"
            return
        }
        -re {(^|\n)ROSETTA_RIP_EXPORT FAIL (preflight|interfaces|default_route|namespace|configure|commit|readback|route_lookup|next_hop|peer_setup|peer_start|peer_output|peer_failed|unexpected_router_export|observation|positive_control|negative_control|withdrawal|cleanup|internal)\r*\n} {
            puts $out "fail $expect_out(2,string)"
            exit 1
        }
        timeout { puts $out "fail internal"; exit 124 }
        eof { puts $out "fail internal"; exit 1 }
    }
}

rip_export_readback 24
rip_export_observation 24
rip_export_readback 25
rip_export_observation 25
rip_export_readback WITHDRAW
rip_export_observation WITHDRAWAL
expect {
    -re {(^|\n)ROSETTA_RIP_EXPORT PASS\r*\n} {
        expect {
            -re {(^|\n)ROSETTA_EXIT 0\r*\n} { puts $out "pass"; exit 0 }
            -re {(^|\n)ROSETTA_EXIT [0-9]{1,3}\r*\n} { puts $out "fail internal"; exit 1 }
            timeout { puts $out "fail internal"; exit 124 }
            eof { puts $out "fail internal"; exit 1 }
        }
    }
    -re {(^|\n)ROSETTA_RIP_EXPORT FAIL (preflight|interfaces|default_route|namespace|configure|commit|readback|route_lookup|next_hop|peer_setup|peer_start|peer_output|peer_failed|unexpected_router_export|observation|positive_control|negative_control|withdrawal|cleanup|internal)\r*\n} {
        puts $out "fail $expect_out(2,string)"
        exit 1
    }
    timeout { puts $out "fail internal"; exit 124 }
    eof { puts $out "fail internal"; exit 1 }
}
