# QMP is confined to two private FIFOs in the disposable container.
# The caller passes only an ordered phase name, never arbitrary monitor input.
proc lacp_open {} {
    global lacp_in lacp_out lacp_dir
    set lacp_dir [exec mktemp -d /tmp/rosetta-qmp.XXXXXXXX]
    set pipe "$lacp_dir/control"
    exec mkfifo -m 600 "$pipe.in" "$pipe.out"
    set lacp_in [open "$pipe.in" {RDWR NONBLOCK}]
    set lacp_out [open "$pipe.out" {RDWR NONBLOCK}]
    fconfigure $lacp_in -buffering line -translation lf
    fconfigure $lacp_out -buffering line -translation auto
    return "pipe:$pipe"
}
proc lacp_close {} {
    global lacp_in lacp_out lacp_dir
    catch {close $lacp_in}
    catch {close $lacp_out}
    catch {file delete -- "$lacp_dir/control.in" "$lacp_dir/control.out" $lacp_dir}
}
proc lacp_reply {greeting} {
    global lacp_out
    for {set n 0} {$n < 150} {incr n} {
        if {[gets $lacp_out line] < 0} { after 20; continue }
        if {[string length $line] > 4096} { error "oversize reply" }
        set line [string map {" " "" "\t" ""} $line]
        if {$greeting && [string first "\{\"QMP\":" $line] == 0} { return }
        if {!$greeting && $line eq {{"return":{}}}} { return }
        if {[string first "\{\"event\":" $line] == 0} { continue }
        error "monitor rejected command"
    }
    error "monitor timeout"
}
proc lacp_change {stage} {
    global lacp_in
    switch -exact -- $stage {
        loss0 { set pair {0 2}; set up false }
        restored0 { set pair {0 2}; set up true }
        loss1 { set pair {1 3}; set up false }
        restored1 { set pair {1 3}; set up true }
        default { error "unrecognized transition" }
    }
    if {$stage eq "loss0"} {
        lacp_reply 1
        puts $lacp_in {{"execute":"qmp_capabilities"}}
        lacp_reply 0
    }
    foreach number $pair {
        puts $lacp_in [format {{"execute":"set_link","arguments":{"name":"wire%d","up":%s}}} $number $up]
        lacp_reply 0
    }
}
