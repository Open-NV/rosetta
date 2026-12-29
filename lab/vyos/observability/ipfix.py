"""Fixed entry point for the isolated IPFIX trial."""

if __name__ == "__main__":
    from probe import main

    raise SystemExit(main(ipfix=True))
