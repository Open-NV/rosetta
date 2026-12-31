# Synthetic equivalent device variants

The [fleet manifest](../fleet.json) pairs seven files here with their same-name inputs in [devices](../). IOS XR uses a [separate pair](../fleet/) without the explicit MTU. The [original XR variant](iosxr.cfg) retains the MTU for hardware review. The variants preserve modeled settings while changing independent stanza order or JSON formatting. Run the [batch comparison](../../../docs/fleet.md) to check all eight. These synthetic pairs provide offline regression evidence only.
