"""Trial three checks the active policy and port independently of preceding commits."""

if __package__:
    from lab.vyos.qos import probe as worker
else:
    import worker


def select(lines, group):
    result = []
    profile = group[0].split()[4]
    port = group[-1].split()[3]
    for line in lines:
        if not line.startswith("set qos "):
            continue
        try:
            tokens = worker.shlex.split(line)
        except ValueError:
            raise worker.Failed("readback") from None
        if (tokens[2:3] == ["policy"] and tokens[4:5] == [profile]) or (
            tokens[2:3] == ["interface"] and tokens[3:4] == [port]
        ):
            result.append(line)
    return worker.encode(result, group)


def readback(expected):
    lo = next(start for _, _, _, start, end in worker.CASES if end == len(expected))
    script = worker.SHELL + ["run show configuration commands"]
    output = worker.run(worker.LAUNCH, "show", ("\n".join(script) + "\n").encode("ascii"), 45)
    return select(output.splitlines(), expected[lo:])


if __name__ == "__main__":
    worker.readback = readback
    raise SystemExit(worker.main())
