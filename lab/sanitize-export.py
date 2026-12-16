"""Write a copy of a RouterOS export that can go to an outside service, for example a language model.

The copy keeps the structure of the configuration, and it looks like a real configuration: it does not use
documentation ranges.

- An address keeps its class: an RFC 1918 or shared address stays in its block, a ULA stays a ULA, and a global
  address stays global with the same first 8 bits (IPv4) or 16 bits (IPv6). The other bits of the network part are
  changed with a keyed, prefix-preserving permutation, so subnets, ranges and list entries still contain the same
  addresses. The network part of an address is its longest subnet in the export, or 24 bits (IPv4) and 64 bits (IPv6).
  The host bits do not change, so .1 and ::1 stay.
- Special addresses (loopback, multicast, bogon blocks, and global blocks of /16 or shorter in IPv4 and /32 or shorter
  in IPv6) do not change. Public resolver addresses in KEEP do not change.
- A MAC address keeps its vendor part (OUI); the other 3 bytes change. An EUI-64 interface identifier and the MAC
  address of a DUID-LL or DUID-LLT change in the same way as the MAC address.
- A private AS number changes to another private AS number. The digits of a PPPoE account (user=digits@isp) change.
- A WireGuard key, an SSH public key, a 32-digit hexadecimal identifier (for example a Cloudflare zone or record id),
  the software id and the host part of a RouterOS cloud DDNS name change to random-looking values of the same form.
- Names change with a table of the operator (--names): one "old new" pair on each line. The match ignores case and
  keeps the case form of each match. "<old> new" matches only a whole word.

The same key file gives the same copy. Keep the key file and the table of names private: with the key, a search over
the possible values can find a short original value, for example an account number. Run the script with the repository
.venv. The summary goes to stderr; it names no values.

The script does not find every private value. Read the copy before it leaves the host, and add the names that remain
to the table.
"""

import base64
import hashlib
import hmac
import ipaddress
import os
import re
import secrets
from pathlib import Path

import click

KEEP = {
    "1.1.1.1",
    "1.0.0.1",
    "8.8.8.8",
    "8.8.4.4",
    "9.9.9.9",
    "2606:4700:4700::1111",
    "2606:4700:4700::1001",
    "2001:4860:4860::8888",
    "2001:4860:4860::8844",
}
# (block, bits that stay) for IPv4 addresses that are not global.
V4_BLOCKS = [("10.0.0.0/8", 8), ("172.16.0.0/12", 12), ("192.168.0.0/16", 16), ("100.64.0.0/10", 10)]

# Each kind of value is one alternative of TOKEN, so that a name of the table cannot change a part of a value.
V4 = r"(?<![\w.:])(?P<v4>\d{1,3}(?:\.\d{1,3}){3})(?:/(?P<v4len>\d{1,2}))?(?![\w.])"
V6 = r"(?<![\w.:])(?P<v6>(?:[0-9A-Fa-f]{1,4})?(?::[0-9A-Fa-f]{0,4}){2,7})(?P<v6zone>%[\w-]+)?(?:/(?P<v6len>\d{1,3}))?(?![\w:.])"
MAC = r"(?<![\w:])(?P<mac>(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})(?![\w:])"
WG_KEY = r"(?<![A-Za-z0-9+/])(?P<wg>[A-Za-z0-9+/]{43}=)(?![A-Za-z0-9+/=])"
SSH_KEY = r"\b(?P<sshkind>ssh-ed25519) (?P<ssh>AAAA[A-Za-z0-9+/]+=*)"
HEX_ID = r"(?<![0-9A-Za-z])(?P<hex>[0-9a-f]{32})(?![0-9A-Za-z])"
DDNS = r"\b(?P<ddns>[0-9a-f]{12})(?P<ddnstail>\.sn\.mynetname\.net)\b"
PRIVATE_ASN = ((64512, 65534), (4200000000, 4294967294))
ACCOUNT = r"(?<=user=)(?P<account>\d{5,})(?=@)"
ASN = r"(?<=[\s.]as=)(?P<asn>\d+)(?![\w.])"
DUID = r"(?<=duid=)(?P<duidhead>00030001|00010001[0-9a-f]{8})(?P<duidmac>[0-9a-f]{12})(?![0-9a-f])"
SOFTWARE_ID = r"(?P<swidhead># software id = )(?P<swid>[A-Z0-9]{4}-[A-Z0-9]{4})"
TOKEN = re.compile("|".join((SOFTWARE_ID, ACCOUNT, ASN, DUID, SSH_KEY, DDNS, HEX_ID, MAC, WG_KEY, V4, V6)))


class Mapper:
    def __init__(self, key: bytes, subnets: dict[int, list[ipaddress._BaseNetwork]]):
        self.key = key
        self.subnets = subnets
        self.count: dict[str, int] = {}
        self.originals: set[str] = set()

    def _bit(self, *parts) -> int:
        return hmac.new(self.key, "|".join(map(str, parts)).encode(), hashlib.sha256).digest()[0] & 1

    def _bytes(self, n: int, *parts) -> bytes:
        return hmac.new(self.key, "|".join(map(str, parts)).encode(), hashlib.sha256).digest()[:n]

    def _permute(self, family: int, value: int, start: int, end: int) -> int:
        """Change bits start..end-1 (from the most significant bit); each change depends on the bits before it."""
        width = 32 if family == 4 else 128
        out = value
        for i in range(start, end):
            prefix = value >> (width - i)
            if self._bit(family, i, prefix):
                out ^= 1 << (width - 1 - i)
        return out

    def _network_bits(self, address) -> int:
        # A broad block, for example a bogon list entry, is not the network of the address.
        lengths = [n.prefixlen for n in self.subnets[address.version] if address in n]
        return max([24 if address.version == 4 else 64, *lengths])

    def _note(self, kind: str, original: str) -> None:
        self.count[kind] = self.count.get(kind, 0) + 1
        self.originals.add(original.lower())

    def address(self, text: str, length: str | None) -> str:
        address = ipaddress.ip_address(text)
        family, width = address.version, address.max_prefixlen
        plen = int(length) if length is not None else width
        value = int(address)
        if text in KEEP:
            return text
        keep, public = None, False
        if family == 4:
            for block, bits in V4_BLOCKS:
                if address in ipaddress.ip_network(block):
                    keep = bits
            if keep is None and address.is_global and not address.is_multicast and plen > 16:
                keep, public = 8, True
        else:
            if address in ipaddress.ip_network("fc00::/7"):
                keep = 8
            elif address in ipaddress.ip_network("2000::/3") and address.is_global and plen > 32:
                keep, public = 16, True
        out = value
        if keep is not None:
            end = self._network_bits(address)
            out = self._permute(family, value, keep, max(keep, end))
            if plen < width and value & ((1 << (width - plen)) - 1) == 0:
                out &= ~((1 << (width - plen)) - 1) & ((1 << width) - 1)
        if family == 6:
            out = self._eui64(out)
        if out == value:
            return text
        mapped = ipaddress.ip_address(out)
        if public and not mapped.is_global:
            raise SystemExit("sanitize-export: a global address maps into a special range; use another key")
        self._note(f"IPv{family} address", text)
        return str(mapped)

    def _eui64(self, value: int) -> int:
        iid = value.to_bytes(16, "big")[8:]
        if iid[3:5] != b"\xff\xfe":
            return value
        oui = bytes([iid[0] ^ 0x02]) + iid[1:3]
        nic = self._nic(oui, iid[5:8])
        return (value >> 64 << 64) | int.from_bytes(iid[:5] + nic, "big")

    def _nic(self, oui: bytes, nic: bytes) -> bytes:
        return self._bytes(3, "mac", oui.hex(), nic.hex())

    def mac(self, text: str) -> str:
        raw = bytes.fromhex(text.replace(":", ""))
        out = raw[:3] + self._nic(raw[:3], raw[3:])
        self._note("MAC address", text)
        mapped = ":".join(f"{b:02X}" for b in out)
        return mapped if text.isupper() or not text.islower() else mapped.lower()

    def key_value(self, text: str) -> str:
        self._note("WireGuard key", text)
        return base64.b64encode(self._bytes(32, "wg", text)).decode()

    def ddns(self, text: str) -> str:
        self._note("DDNS name", text)
        return self._bytes(6, "ddns", text).hex()

    def ssh_key(self, kind: str, text: str) -> str:
        self._note("SSH key", text)
        blob = len(kind).to_bytes(4, "big") + kind.encode() + (32).to_bytes(4, "big") + self._bytes(32, "ssh", text)
        return f"{kind} {base64.b64encode(blob).decode()}"

    def digits(self, text: str) -> str:
        self._note("account number", text)
        value = int.from_bytes(self._bytes(8, "digits", text), "big") % 10 ** len(text)
        return str(value).zfill(len(text))

    def asn(self, text: str) -> str:
        """A private AS number stays in its private range; a public AS number does not change."""
        for low, high in PRIVATE_ASN:
            if low <= int(text) <= high:
                self._note("AS number", text)
                return str(low + int.from_bytes(self._bytes(8, "asn", text), "big") % (high - low + 1))
        return text

    def hex_id(self, text: str) -> str:
        self._note("hexadecimal id", text)
        return self._bytes(16, "hex-id", text).hex()

    def software_id(self, text: str) -> str:
        self._note("software id", text)
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        chars = "".join(alphabet[b % len(alphabet)] for b in self._bytes(8, "software-id", text))
        return chars[:4] + "-" + chars[4:]


def _case_like(model: str, word: str) -> str:
    if model.isupper():
        return word.upper()
    if model[:1].isupper():
        return word[:1].upper() + word[1:]
    return word.lower()


def _name_table(path: Path | None) -> tuple[str, dict[str, str]]:
    """Return a pattern that matches each old name, and the new name of each old name in lower case."""
    names, sources = {}, []
    lines = path.read_text().splitlines() if path else []
    # The longest names first: an alternation takes the first alternative that matches.
    for old, new in sorted((line.split() for line in lines if line.strip() and not line.startswith("#")), key=lambda t: -len(t[0])):
        if old.startswith("<") and old.endswith(">"):
            old = old[1:-1]
            sources.append(r"(?<![A-Za-z0-9])" + re.escape(old) + r"(?![A-Za-z0-9])")
        else:
            sources.append(re.escape(old))
        names[old.lower()] = new
    return (r"(?P<name>(?i:" + "|".join(sources) + "))") if sources else "", names


def _subnets(text: str) -> dict[int, list]:
    subnets: dict[int, list] = {4: [], 6: []}
    for m in TOKEN.finditer(text):
        try:
            if m["v4"] and m["v4len"]:
                net = ipaddress.ip_network(f"{m['v4']}/{m['v4len']}", False)
            elif m["v6"] and m["v6len"]:
                net = ipaddress.ip_network(f"{m['v6']}/{m['v6len']}", False)
            else:
                continue
        except ValueError:
            continue
        if 0 < net.prefixlen < net.max_prefixlen:
            subnets[net.version].append(net)
    return subnets


@click.command()
@click.argument("export", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.argument("output", type=click.Path(dir_okay=False, path_type=Path))
@click.option("--key-file", required=True, type=click.Path(dir_okay=False, path_type=Path), help="Made if it does not exist.")
@click.option("--names", type=click.Path(exists=True, dir_okay=False, path_type=Path), help="The table of names.")
def main(export: Path, output: Path, key_file: Path, names: Path | None) -> None:
    if output.exists():
        raise SystemExit(f"sanitize-export: {output} exists")
    if not key_file.exists():
        fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.write(fd, secrets.token_hex(32).encode())
        os.close(fd)
    key = key_file.read_bytes().strip()
    # Join the continuation lines first: a continuation can split a value. Keep each continuation at its position, and
    # put it back at the same position of the copy, so that the copy has the same line numbers.
    raw = export.read_bytes().decode("utf-8", "surrogateescape")
    text, breaks, last = "", [], 0
    for m in re.finditer(r"\\\r?\n    ", raw):
        text += raw[last : m.start()]
        breaks.append((len(text), m[0]))
        last = m.end()
    text += raw[last:]
    mapper = Mapper(key, _subnets(text))
    name_source, new_names = _name_table(names)
    # A private AS number of an "as=" field can also occur in names and in routing filters: change each occurrence.
    private = {m["asn"] for m in TOKEN.finditer(text) if m["asn"] and any(lo <= int(m["asn"]) <= hi for lo, hi in PRIVATE_ASN)}
    asns = sorted(private, key=len, reverse=True)
    asn_source = r"(?<![0-9])(?P<asnword>" + "|".join(asns) + r")(?![0-9])" if asns else ""
    tokens = re.compile("|".join(filter(None, (TOKEN.pattern, asn_source, name_source))))
    name_hits: dict[str, int] = {}

    def rename(old: str) -> str:
        name_hits[old.lower()] = name_hits.get(old.lower(), 0) + 1
        mapper.originals.add(old.lower())
        return _case_like(old, new_names[old.lower()])

    def token(m: re.Match) -> str:
        try:
            if m["name"]:
                return rename(m["name"])
            if m["swid"]:
                return m["swidhead"] + mapper.software_id(m["swid"])
            if m["account"]:
                return mapper.digits(m["account"])
            if m["asn"] or m["asnword"]:
                return mapper.asn(m["asn"] or m["asnword"])
            if m["duidmac"]:
                mac = ":".join(m["duidmac"][i : i + 2] for i in range(0, 12, 2))
                return m["duidhead"] + mapper.mac(mac).replace(":", "").lower()
            if m["ssh"]:
                return mapper.ssh_key(m["sshkind"], m["ssh"])
            if m["ddns"]:
                return mapper.ddns(m["ddns"]) + m["ddnstail"]
            if m["hex"]:
                return mapper.hex_id(m["hex"])
            if m["mac"]:
                return mapper.mac(m["mac"])
            if m["wg"]:
                return mapper.key_value(m["wg"])
            if m["v4"]:
                return mapper.address(m["v4"], m["v4len"]) + (f"/{m['v4len']}" if m["v4len"] else "")
            address = mapper.address(m["v6"], m["v6len"])
            return address + (m["v6zone"] or "") + (f"/{m['v6len']}" if m["v6len"] else "")
        except ValueError:
            return m[0]  # not an address, for example a time such as 00:00:30

    # Each part: (start in the text, end in the text, start in the copy, the new text).
    parts, last, done = [], 0, 0
    for m in tokens.finditer(text):
        for start, end, new in ((last, m.start(), text[last : m.start()]), (m.start(), m.end(), token(m))):
            parts.append((start, end, done, new))
            done += len(new)
        last = m.end()
    parts.append((last, len(text), done, text[last:]))
    result = "".join(new for *_, new in parts)

    # A continuation goes into the same part of the copy, at the same distance from the start of the part. In a value
    # that is shorter in the copy, it goes to the end of the value.
    joined, pieces, cut, i = result, [], 0, 0
    for offset, separator in breaks:
        while parts[i][1] < offset:
            i += 1
        start, _, copy_start, new = parts[i]
        position = copy_start + min(offset - start, len(new))
        pieces += [joined[cut:position], separator]
        cut = position
    result = "".join(pieces) + joined[cut:]

    # A range must stay in order.
    for a, b in re.findall(r"(?<![\w.:])(\d{1,3}(?:\.\d{1,3}){3})-(\d{1,3}(?:\.\d{1,3}){3})(?![\w.])", result):
        if ipaddress.IPv4Address(a) > ipaddress.IPv4Address(b):
            raise SystemExit("sanitize-export: an address range changed its order; use another key")
    left = [o for o in mapper.originals if o and o in joined.lower()]
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.write(fd, result.encode("utf-8", "surrogateescape"))
    os.close(fd)
    summary = ", ".join(f"{n} {k}" for k, n in sorted(mapper.count.items()))
    click.echo(f"sanitize-export: changed {summary}; {sum(name_hits.values())} names", err=True)
    click.echo(f"sanitize-export: {len(left)} original values still occur in the output", err=True)
    if len(new_names) != len(name_hits):
        click.echo(f"sanitize-export: {len(new_names) - len(name_hits)} names of the table do not occur", err=True)


if __name__ == "__main__":
    main()
