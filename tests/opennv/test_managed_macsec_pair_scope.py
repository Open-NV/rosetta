from opennv_rosetta.macsec_pair import check_macsec_pair

LEFT = """mka policy LEFT-POLICY
 macsec-cipher-suite gcm-aes-128
 key-server priority 10
!
interface TenGigabitEthernet0/0/5
 macsec
 mka policy LEFT-POLICY
 mka pre-shared-key key-chain LEFT-CHAIN
 macsec access-control must-secure
 macsec replay-protection window-size 64
 no shutdown
"""

RIGHT = """mka policy RIGHT-POLICY
 macsec-cipher-suite gcm-aes-128
 key-server priority 20
!
interface TenGigabitEthernet0/0/5
 macsec
 mka policy RIGHT-POLICY
 mka pre-shared-key key-chain RIGHT-CHAIN
 macsec access-control must-secure
 macsec replay-protection window-size 64
 no shutdown
"""


def pair(left=LEFT, right=RIGHT):
    return check_macsec_pair("iosxe_sdwan", left, "iosxe_sdwan", right)


def test_standalone_managed_physical_pair_remains_accepted():
    result = pair()
    assert result.passed_pair_checks
    assert not result.issues


def test_managed_channel_group_member_is_outside_pair_scope():
    result = pair(
        LEFT.replace(
            "interface TenGigabitEthernet0/0/5\n",
            "interface TenGigabitEthernet0/0/5\n channel-group 12 mode active\n",
        )
    )
    assert not result.passed_pair_checks
    assert "left-managed-macsec-channel-group-scope-unsupported" in result.issues


def test_managed_subinterface_is_not_a_physical_pair_endpoint():
    subinterface = (
        "interface TenGigabitEthernet0/0/5.200\n macsec replay-protection window-size 64\n"
    )
    result = pair(right=subinterface)
    assert not result.passed_pair_checks
    assert "right-attachment-not-physical" in result.issues


def test_explicit_wire_policy_mismatch_blocks_pair():
    left = LEFT.replace(
        " key-server priority 10\n", " key-server priority 10\n confidentiality-offset\n"
    )
    right = RIGHT.replace(
        " key-server priority 20\n", " key-server priority 20\n no confidentiality-offset\n"
    )
    result = pair(left, right)
    assert not result.passed_pair_checks
    assert "managed-policy-confidentiality-offset-mismatch" in result.issues


def test_asymmetric_wire_policy_evidence_is_reviewed_without_inference():
    left = LEFT.replace(
        " key-server priority 10\n", " key-server priority 10\n include-icv-indicator\n"
    )
    result = pair(left, RIGHT)
    assert result.passed_pair_checks
    assert "managed-policy-include-icv-indicator-not-explicit-on-both" in result.reviews


def test_directional_policy_differences_and_asymmetric_presence_are_reviewed():
    left = LEFT.replace(
        " key-server priority 10\n",
        " key-server priority 10\n delay-protection\n sak-rekey interval 300\n",
    )
    right = RIGHT.replace(
        " key-server priority 20\n",
        " key-server priority 20\n delay-protection\n sak-rekey interval 600\n",
    )
    result = pair(left, right)
    assert result.passed_pair_checks
    assert "managed-directional-policy-sak-rekey-interval-differs" in result.reviews

    left = LEFT.replace(" key-server priority 10\n", " key-server priority 10\n delay-protection\n")
    result = pair(left, RIGHT)
    assert result.passed_pair_checks
    assert "managed-directional-policy-delay-protection-not-explicit-on-both" in result.reviews


def test_explicit_zero_replay_window_is_reviewed():
    left = LEFT.replace("window-size 64", "window-size 0")
    result = pair(left, RIGHT)
    assert result.passed_pair_checks
    assert "left-managed-replay-window-zero-review-required" in result.reviews
