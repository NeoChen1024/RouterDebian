"""Run a command in a lab VM through the QEMU guest agent, without SSH.

The guest agent uses a virtio serial channel, so a firewall or a network change in the VM does not stop it. Use it
to inspect or restore a VM that SSH cannot reach.

- Debian VM: the command runs as root with /bin/sh -c.
- RouterOS (--routeros): the command is a RouterOS script. The CHR agent runs the script in input-data when the
  path is empty, and refuses other paths with "Invalid path" (lab, RouterOS 7.25.3, agent version 2.10.50).

The output of the command goes to stdout and stderr. The exit code is the exit code of the command.
"""

import base64
import json
import subprocess
import sys
import time

import click


def agent(vm: str, connect: str, execute: str, arguments: dict) -> dict:
    request = json.dumps({"execute": execute, "arguments": arguments})
    result = subprocess.run(
        ["virsh", "-c", connect, "qemu-agent-command", vm, request], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise click.ClickException(result.stderr.strip())
    return json.loads(result.stdout)["return"]


@click.command()
@click.argument("vm")
@click.argument("command")
@click.option("--routeros", is_flag=True, help="COMMAND is a RouterOS script (rd-chr).")
@click.option("--timeout", default=60.0, show_default=True, help="Seconds to wait for the command to end.")
@click.option("--connect", default="qemu:///system", show_default=True, help="libvirt URI.")
def main(vm, command, routeros, timeout, connect) -> None:
    if routeros:
        script = base64.b64encode(command.encode() + b"\n").decode()
        arguments = {"path": "", "input-data": script, "capture-output": True}
    else:
        arguments = {"path": "/bin/sh", "arg": ["-c", command], "capture-output": True}
    pid = agent(vm, connect, "guest-exec", arguments)["pid"]
    deadline = time.monotonic() + timeout
    while True:
        status = agent(vm, connect, "guest-exec-status", {"pid": pid})
        if status["exited"]:
            break
        if time.monotonic() > deadline:
            raise click.ClickException(f"command still runs after {timeout} s (guest pid {pid})")
        time.sleep(0.2)
    sys.stdout.buffer.write(base64.b64decode(status.get("out-data", "")))
    sys.stderr.buffer.write(base64.b64decode(status.get("err-data", "")))
    for stream in ("out", "err"):
        if status.get(f"{stream}-truncated"):
            click.echo(f"vm-exec: the agent truncated std{stream}", err=True)
    sys.exit(status.get("exitcode", 1))


if __name__ == "__main__":
    main()
