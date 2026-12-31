interfaces {
    ethernet eth0 {
        description "Branch WAN"
        vif 410 {
            address 198.51.100.2/30
            address 2001:db8:410::2/64
        }
    }
}
