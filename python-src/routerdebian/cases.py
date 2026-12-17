"""Generate test packets ("cases") from the firewall filter rules of a parsed RouterOS export.

For each rule the generator makes one packet that satisfies all matchers of the rule, and for each matcher one packet
that is just outside it while it satisfies the other matchers. It does not predict what a router does with a packet:
the RouterOS VM and the Debian VM give the outcomes (docs/differential-test.md). A rule that a packet satisfies can
still be shadowed by an earlier rule; the lab test reports that.

Version 1 covers the filter menus of IPv4 and IPv6, the input and forward chains, and custom chains that a jump
reaches from them. A rule with a matcher that the generator does not model gets the status "not covered", with the
name of the matcher. Messages carry names only, never values, because a value can be a secret.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from typing import Callable, Iterable

from routerdebian.rsc import Command, Export

MENUS = {"/ip firewall filter": 4, "/ipv6 firewall filter": 6}
BASE_CHAINS = ("input", "forward")

# Rule attributes that are not matchers.
NOT_MATCHERS = frozenset(
    {"action", "chain", "comment", "disabled", "log", "log-prefix", "jump-target", "reject-with", "place-before"}
)
INTERFACE_KEYS = {"in-interface": "in", "out-interface": "out", "in-interface-list": "in", "out-interface-list": "out"}
ADDRESS_KEYS = {"src-address": "src", "dst-address": "dst", "src-address-list": "src", "dst-address-list": "dst"}
PORT_KEYS = {"src-port": "sport", "dst-port": "dport"}
# IP protocol numbers of the names that the generator uses or accepts in a protocol matcher.
PROTOCOLS = {"icmp": 1, "igmp": 2, "tcp": 6, "udp": 17, "gre": 47, "icmpv6": 58, "ospf": 89, "vrrp": 112, "sctp": 132}
PORT_PROTOCOLS = ("tcp", "udp")

# Connection states of a connection-state matcher, in the order the generator tries them.
STATES = ("new", "established", "related", "invalid", "untracked")
# ICMP types: echo request and echo reply, and a destination-unreachable error (port unreachable / for IPv6 port
# unreachable), for each family.
ECHO_REQUEST = {4: (8, 0), 6: (128, 0)}
ECHO_REPLY = {4: (0, 0), 6: (129, 0)}
PORT_UNREACHABLE = {4: (3, 3), 6: (1, 4)}

DEFAULT_SPORT = 40000
DEFAULT_DPORT = 33434
# Addresses outside every network of the export, for a source or destination behind a default route.
REMOTE = {4: ["203.0.113.200", "198.51.100.200"], 6: ["2001:db8:ffff::200", "2001:db8:fffe::200"]}


class NotCovered(Exception):
    """The generator cannot make cases for a rule. The message names the reason, without values."""


Ranges = list[tuple[int, int]]


@dataclass
class Condition:
    """One matcher of a rule: a field of the packet and the values that satisfy it."""

    key: str
    # The packet field: in, out, src, dst, protocol, sport, dport or icmp.
    target: str
    negated: bool
    # Integer ranges for addresses, ports and protocols; names for interfaces; (type, code low, code high) for ICMP.
    values: object
    # Values to try first: the edges of the set and the values just outside them.
    inside: list = field(default_factory=list)
    outside: list = field(default_factory=list)

    def matches(self, value) -> bool:
        if self.target in ("in", "out", "state"):
            hit = value in self.values
        elif self.target == "icmp":
            icmp_type, low, high = self.values
            hit = value is not None and value[0] == icmp_type and low <= value[1] <= high
        else:
            hit = value is not None and any(lo <= value <= hi for lo, hi in self.values)
        return hit != self.negated


@dataclass
class Rule:
    menu: str
    family: int
    line: int
    chain: str
    action: str
    jump_target: str | None
    disabled: bool
    comment: str | None
    conditions: list[Condition]
    # Matchers that do not change the cases, for example connection-state=new for a single new packet.
    assumed: list[str]
    not_covered: str | None


@dataclass
class Packet:
    ingress: str
    src: int
    dst: int
    protocol: int
    sport: int | None
    dport: int | None
    icmp: tuple[int, int] | None
    icmp_id: int
    state: str = "new"
    tcp_flags: str | None = None
    tcp_seq: int | None = None
    tcp_ack: int | None = None
    # For an ICMP error: the header of the packet that the error refers to.
    quote: Packet | None = None


def _split_negation(value: str) -> tuple[bool, str]:
    return (True, value[1:]) if value.startswith("!") else (False, value)


def _address_ranges(family: int, text: str) -> Ranges:
    """Parse "a/len", "a" or "a-b". Raise ValueError for anything else, for example a DNS name."""
    if "-" in text and "/" not in text:
        lo_text, hi_text = text.split("-", 1)
        lo, hi = ipaddress.ip_address(lo_text), ipaddress.ip_address(hi_text)
        if lo.version != family or hi.version != family or int(hi) < int(lo):
            raise ValueError
        return [(int(lo), int(hi))]
    net = ipaddress.ip_network(text, strict=False)
    if net.version != family:
        raise ValueError
    return [(int(net.network_address), int(net.broadcast_address))]


def _port_ranges(text: str) -> Ranges:
    ranges = []
    for part in text.split(","):
        lo, _, hi = part.partition("-")
        lo_i, hi_i = int(lo), int(hi or lo)
        if not 0 <= lo_i <= hi_i <= 65535:
            raise ValueError
        ranges.append((lo_i, hi_i))
    return ranges


def _edges(ranges: Ranges, limit: int) -> tuple[list[int], list[int]]:
    """Values inside the ranges (near the edges, network addresses avoided) and values just outside them."""
    inside, outside = [], []
    for lo, hi in ranges:
        inside += [lo + 1, hi - 1] if hi - lo >= 2 else [lo, hi]
        outside += [v for v in (lo - 1, hi + 1) if 0 <= v <= limit]
    return inside, outside


@dataclass
class Model:
    """The parts of an export that the generator needs: addresses, routes, interface lists and address lists."""

    family: int
    # (network low, network high, prefix length, interface)
    connected: list[tuple[int, int, int, str]]
    local: set[int]
    # (network low, network high, prefix length, interface), static routes resolved to an interface
    routes: list[tuple[int, int, int, str]]
    interfaces: list[str]
    interface_lists: dict[str, list[str]]
    unsupported_lists: set[str]
    address_lists: dict[str, Ranges]
    named_list_entries: set[str]
    # Interfaces that the probe can reach. A case enters and leaves the router only through these.
    usable: list[str] = field(default_factory=list)

    @property
    def limit(self) -> int:
        return 2**32 - 1 if self.family == 4 else 2**128 - 1

    def route(self, address: int) -> str | None:
        best = None
        for lo, hi, length, iface in self.connected + self.routes:
            if lo <= address <= hi and (best is None or length > best[0]):
                best = (length, iface)
        return best[1] if best else None

    def subnet_of(self, iface: str) -> tuple[int, int] | None:
        for lo, hi, _, i in self.connected:
            if i == iface:
                return lo, hi
        return None


def build_model(export: Export, family: int, usable: list[str] | None = None) -> Model:
    ip = "/ip" if family == 4 else "/ipv6"
    connected, local = [], set()
    for c in export.menu(f"{ip} address"):
        if c.verb != "add" or c.get("disabled") == "yes" or not c.get("address") or not c.get("interface"):
            continue
        if c.get("from-pool"):
            continue  # the prefix comes from DHCPv6 prefix delegation and is not in the export
        text = c.get("address")
        if family == 6 and "/" not in text:
            text += "/64"  # RouterOS 7.25.3 omits the default /64 in the export; print as-value reports it
        iface = ipaddress.ip_interface(text)
        connected.append(
            (int(iface.network.network_address), int(iface.network.broadcast_address), iface.network.prefixlen, c.get("interface"))
        )
        local.add(int(iface.ip))

    def via(gateway: str) -> str | None:
        try:
            address = int(ipaddress.ip_address(gateway))
        except ValueError:
            return gateway  # an interface name
        for lo, hi, _, i in connected:
            if lo <= address <= hi:
                return i
        return None

    routes = []
    for c in export.menu(f"{ip} route"):
        if c.verb != "add" or c.get("disabled") == "yes" or c.get("routing-table", "main") != "main":
            continue
        dst, gateway = c.get("dst-address", "0.0.0.0/0" if family == 4 else "::/0"), c.get("gateway")
        iface = via(gateway) if gateway else None
        if iface:
            net = ipaddress.ip_network(dst)
            routes.append((int(net.network_address), int(net.broadcast_address), net.prefixlen, iface))

    if family == 4:
        # A client that adds a default route. The default of add-default-route is "yes" for /ip dhcp-client and "no"
        # for /interface pppoe-client (lab: RouterOS 7.25.3, print as-value of a client without the attribute).
        clients = [(c.get("interface"), c.get("add-default-route", "yes")) for c in export.menu("/ip dhcp-client")]
        clients += [(c.get("name"), c.get("add-default-route", "no")) for c in export.menu("/interface pppoe-client")]
    else:
        # The default of add-default-route for /ipv6 dhcp-client is "no" (lab: RouterOS 7.25.3, print detail).
        clients = [(c.get("interface"), c.get("add-default-route", "no")) for c in export.menu("/ipv6 dhcp-client")]
    for iface, add_default in clients:
        if iface and add_default == "yes":
            routes.append((0, 2 ** (32 if family == 4 else 128) - 1, 0, iface))

    interfaces = list(dict.fromkeys(i for *_, i in connected + routes))
    members: dict[str, list[str]] = {}
    include: dict[str, list[str]] = {}
    exclude: dict[str, list[str]] = {}
    for c in export.menu("/interface list"):
        name = c.get("name")
        if c.verb == "add" and name:
            members.setdefault(name, [])
            include[name] = [i for i in (c.get("include") or "").split(",") if i]
            exclude[name] = [i for i in (c.get("exclude") or "").split(",") if i]
    for c in export.menu("/interface list member"):
        if c.verb == "add" and c.get("disabled") != "yes" and c.get("list") and c.get("interface"):
            members.setdefault(c.get("list"), []).append(c.get("interface"))
            if c.get("interface") not in interfaces:
                interfaces.append(c.get("interface"))
    members["all"] = list(interfaces)
    members["none"] = []

    lists: dict[str, list[str]] = {}
    unsupported_lists = set()

    def resolve(name: str, seen: tuple[str, ...]) -> list[str]:
        """Members of a list: its own members and those of the included lists, less those of the excluded lists."""
        if name in seen or name not in members:
            raise KeyError(name)
        result = list(members[name])
        for other in include.get(name, []):
            result += [i for i in resolve(other, seen + (name,)) if i not in result]
        removed = {i for other in exclude.get(name, []) for i in resolve(other, seen + (name,))}
        return [i for i in result if i not in removed]

    for name in members:
        try:
            lists[name] = resolve(name, ())
        except KeyError:
            unsupported_lists.add(name)  # a loop or an unknown list in include or exclude

    address_lists: dict[str, Ranges] = {}
    named = set()
    for c in export.menu(f"{ip} firewall address-list"):
        if c.verb != "add" or c.get("disabled") == "yes" or not c.get("list") or not c.get("address"):
            continue
        try:
            address_lists.setdefault(c.get("list"), []).extend(_address_ranges(family, c.get("address")))
        except ValueError:
            named.add(c.get("list"))  # a DNS name: RouterOS resolves it, the generator cannot
    model = Model(family, connected, local, routes, interfaces, lists, unsupported_lists, address_lists, named)
    model.usable = list(usable) if usable is not None else list(interfaces)
    return model


def _condition(model: Model, key: str, raw: str) -> Condition:
    negated, text = _split_negation(raw)
    family = model.family
    if key in ("in-interface", "out-interface"):
        names = set(text.split(","))
        return Condition(key, INTERFACE_KEYS[key], negated, names, sorted(names))
    if key in ("in-interface-list", "out-interface-list"):
        if text in model.unsupported_lists:
            raise NotCovered(f"{key} names a list with an unknown or looping include or exclude")
        if text not in model.interface_lists:
            raise NotCovered(f"{key} names an unknown list")
        members = model.interface_lists[text]
        return Condition(key, INTERFACE_KEYS[key], negated, set(members), list(members))
    if key in ("src-address", "dst-address"):
        try:
            ranges = [r for part in text.split(",") for r in _address_ranges(family, part)]
        except ValueError:
            raise NotCovered(f"{key} has a form that the generator does not model") from None
        inside, outside = _edges(ranges, model.limit)
        return Condition(key, ADDRESS_KEYS[key], negated, ranges, inside, outside)
    if key in ("src-address-list", "dst-address-list"):
        if text in model.named_list_entries:
            raise NotCovered(f"{key} holds DNS names")
        ranges = model.address_lists.get(text)
        if not ranges:
            raise NotCovered(f"{key} names an empty or unknown list")
        inside, outside = _edges(ranges, model.limit)
        return Condition(key, ADDRESS_KEYS[key], negated, ranges, inside, outside)
    if key in PORT_KEYS:
        try:
            ranges = _port_ranges(text)
        except ValueError:
            raise NotCovered(f"{key} has a form that the generator does not model") from None
        inside, outside = _edges(ranges, 65535)
        return Condition(key, PORT_KEYS[key], negated, ranges, inside, outside)
    if key == "protocol":
        numbers = []
        for part in text.split(","):
            number = PROTOCOLS.get(part) if not part.isdigit() else int(part)
            if number is None:
                raise NotCovered("protocol has a name that the generator does not know")
            numbers.append(number)
        return Condition(key, "protocol", negated, [(n, n) for n in numbers], numbers)
    if key == "connection-state":
        states = text.split(",")
        if not set(states) <= set(STATES):
            raise NotCovered("connection-state has a state that the generator does not know")
        others = [st for st in STATES if st not in states]
        return Condition(key, "state", negated, set(states), [st for st in STATES if st in states], others)
    if key == "icmp-options":
        icmp_type, _, code = text.partition(":")
        low, _, high = code.partition("-")
        try:
            values = (int(icmp_type), int(low or 0), int(high or low or 255))
        except ValueError:
            raise NotCovered("icmp-options has a form that the generator does not model") from None
        if not code:
            values = (values[0], 0, 255)
        return Condition(key, "icmp", negated, values, [(values[0], values[1])], [(values[0] + 1, 0)])
    raise NotCovered(f"matcher {key} is not modelled")


def parse_rule(model: Model, menu: str, command: Command) -> Rule:
    conditions, assumed, reason = [], [], None
    for key, value in command.args:
        if key in NOT_MATCHERS or value is None:
            continue
        try:
            conditions.append(_condition(model, key, value))
        except NotCovered as e:
            reason = reason or str(e)
    return Rule(
        menu,
        model.family,
        command.line,
        command.get("chain", ""),
        command.get("action", "accept"),
        command.get("jump-target"),
        command.get("disabled") == "yes",
        command.get("comment"),
        conditions,
        assumed,
        reason,
    )


def _elements(model: Model, condition: Condition) -> list[Condition]:
    """One condition for each element of a list condition: a port or a range of a port list, an address list entry, a
    member of an interface list. Each element keeps the negation of the condition. A condition with one element gives
    no elements."""
    key, target, negated = condition.key, condition.target, condition.negated
    if target in ("state", "icmp"):
        return []
    if target in ("in", "out"):
        names = list(dict.fromkeys(condition.inside))
        return [Condition(key, target, negated, {n}, [n]) for n in names] if len(names) > 1 else []
    if len(condition.values) < 2:
        return []
    limit = {"sport": 65535, "dport": 65535, "protocol": 255}.get(target, model.limit)
    return [Condition(key, target, negated, [r], *_edges([r], limit)) for r in condition.values]


def _upper_edges(model: Model, condition: Condition) -> list[tuple[str, Condition]]:
    """A condition for the upper edge of each range of an address or port condition, with a variant suffix.

    The other cases use the lower edge first. A translation with a shorter prefix or a shorter port range keeps the
    lower edge, so only a value at the upper edge finds it. The copy keeps all values of the condition; its hints are
    the value just inside the upper edge and the value just above it.
    """
    if condition.target not in ("src", "dst", "sport", "dport"):
        return []
    limit = 65535 if condition.target in ("sport", "dport") else model.limit
    edges = []
    for index, (lo, hi) in enumerate(condition.values, 1):
        if hi == lo:
            continue
        inside = hi - 1 if hi - lo >= 2 else hi
        outside = [hi + 1] if hi < limit else []
        suffix = ":high" if len(condition.values) == 1 else f"#{index}:high"
        edges.append((suffix, Condition(condition.key, condition.target, condition.negated, condition.values, [inside], outside)))
    return edges


def _field(built: tuple[Packet, str | None, list[Packet]], target: str):
    packet, egress, _ = built
    return {"in": packet.ingress, "out": egress}.get(target) if target in ("in", "out") else getattr(packet, target)


def _pick(candidates: Iterable, ok: Callable[[object], bool]):
    for value in candidates:
        if ok(value):
            return value
    return None


class _Builder:
    """Choose packet fields that satisfy a set of conditions, with one condition inverted for a near-miss case."""

    def __init__(self, model: Model, chain: str, conditions: list[Condition], invert: Condition | None, serial: int):
        self.model = model
        # A number for each case, used as the default source port and ICMP id, so that two cases are never one
        # connection in the connection tracking of the router.
        self.serial = serial
        self.chain = chain
        self.conditions = conditions
        self.invert = invert

    def _ok(self, field_name: str, value) -> bool:
        for c in self.conditions:
            if c.target == field_name and c.matches(value) == (c is self.invert):
                return False
        return True

    def _hints(self, field_name: str) -> list:
        hints = []
        for c in self.conditions:
            if c.target == field_name:
                first, second = (c.outside, c.inside) if (c is self.invert) != c.negated else (c.inside, c.outside)
                hints += first + second
        return hints

    def build(self, state: str | None = None) -> tuple[Packet, str | None, list[Packet]]:
        """Build the tested packet, its route egress and the packets that set up its connection state.

        state: the connection state of the tested packet; None means the first state that the matchers allow.
        """
        if state is not None:
            if not self._ok("state", state):
                raise NotCovered("the state does not satisfy connection-state")
            return self._build_state(state)
        reasons = []
        for candidate in dict.fromkeys(self._hints("state") + list(STATES)):
            if self._ok("state", candidate):
                try:
                    return self._build_state(candidate)
                except NotCovered as e:
                    reasons.append(str(e))
        raise NotCovered(reasons[0] if reasons else "no connection state satisfies connection-state")

    def _build_state(self, state: str) -> tuple[Packet, str | None, list[Packet]]:
        m = self.model
        family = m.family
        forward = self.chain == "forward"
        if state == "untracked":
            raise NotCovered("the untracked state needs a notrack rule")
        if state == "related" and not forward:
            raise NotCovered("a related packet to the router needs a connection that the router opens")
        if forward and not any(self._ok("out", i) for i in m.usable):
            raise NotCovered("no usable egress interface satisfies the out-interface matchers")
        usable = list(m.usable)
        if forward and state in ("established", "related"):
            # A reply usually comes from the side of the default route, and its opener from the other side.
            default = {i for lo, hi, length, i in m.routes if length == 0}
            usable.sort(key=lambda i: i not in default)

        def ingress_ok(i: str) -> bool:
            # A forwarded packet leaves through another interface, so the ingress must leave an egress for it.
            egress_left = not forward or any(e != i and self._ok("out", e) for e in m.usable)
            return i in m.usable and self._ok("in", i) and egress_left

        ingress = _pick(dict.fromkeys(self._hints("in") + usable), ingress_ok)
        if ingress is None:
            raise NotCovered("no usable ingress interface satisfies the in-interface matchers")

        tcp, udp, icmp_proto = PROTOCOLS["tcp"], PROTOCOLS["udp"], self._icmp()
        allowed = {
            "new": (udp, tcp, icmp_proto),
            "established": (udp, tcp, icmp_proto) if forward else (icmp_proto,),
            "related": (icmp_proto,),
            "invalid": (tcp,),
        }[state]
        # A new connection can use any protocol (for example GRE, OSPF or VRRP); the other states need one of these.
        protocol = _pick(
            self._hints("protocol") + list(allowed), lambda v: (state == "new" or v in allowed) and self._protocol_ok(v)
        )
        if protocol is None:
            raise NotCovered(f"no protocol satisfies the matchers for the {state} state")
        sport = dport = icmp = None
        if protocol in (tcp, udp):
            sport = _pick(self._hints("sport") + [DEFAULT_SPORT + self.serial % 20000], lambda v: self._ok("sport", v))
            dport = _pick(self._hints("dport") + [DEFAULT_DPORT], lambda v: self._ok("dport", v))
            if sport is None or dport is None:
                raise NotCovered("no port satisfies the port matchers")
        elif protocol == icmp_proto:
            icmp_default = {
                "new": ECHO_REQUEST,
                "established": ECHO_REPLY if forward else ECHO_REQUEST,
                "related": PORT_UNREACHABLE,
            }[state][family]
            icmp = icmp_default if self._ok("icmp", icmp_default) else None
            if state == "new":
                icmp = _pick(self._hints("icmp") + [icmp_default], lambda v: self._ok("icmp", v))
            if icmp is None:
                raise NotCovered(f"no ICMP type satisfies icmp-options for the {state} state")
        elif any(c.target in ("sport", "dport", "icmp") for c in self.conditions):
            raise NotCovered("port or ICMP matchers with another protocol")

        dst, egress = self._destination(ingress)
        src = self._source(ingress, dst)
        packet = Packet(ingress, src, dst, protocol, sport, dport, icmp, self.serial % 65536, state)
        if protocol == tcp:
            packet.tcp_flags, packet.tcp_seq = {"new": ("S", 1000), "established": ("SA", 5000), "invalid": ("SF", 1000)}[state]
        setup: list[Packet] = []
        if state == "established" and forward:
            # The opener goes the other way: the tested packet is the first reply of its connection.
            if m.route(src) != ingress:
                raise NotCovered("the opener of the connection would not route back to the ingress")
            opener = Packet(egress, dst, src, protocol, dport, sport, ECHO_REQUEST[family] if icmp else None, packet.icmp_id)
            if protocol == tcp:
                opener.tcp_flags, opener.tcp_seq = "S", 1000
                packet.tcp_ack = 1001
            setup.append(opener)
        elif state == "established":
            setup.append(Packet(ingress, src, dst, protocol, None, None, icmp, packet.icmp_id))  # the router replies
        elif state == "related":
            if m.route(src) != ingress:
                raise NotCovered("the opener of the connection would not route back to the ingress")
            opener = Packet(egress, dst, src, udp, DEFAULT_SPORT + self.serial % 20000, DEFAULT_DPORT, None, 0)
            packet.quote = opener
            setup.append(opener)
        return packet, egress, setup

    def _icmp(self) -> int:
        return PROTOCOLS["icmp"] if self.model.family == 4 else PROTOCOLS["icmpv6"]

    def _protocol_ok(self, value: int) -> bool:
        if not self._ok("protocol", value):
            return False
        needs_ports = any(c.target in ("sport", "dport") for c in self.conditions)
        needs_icmp = any(c.target == "icmp" for c in self.conditions)
        if needs_ports and value not in (PROTOCOLS["tcp"], PROTOCOLS["udp"]):
            return False
        return not (needs_icmp and value != self._icmp())

    def _addresses(self, field_name: str, preferred: list[int]) -> list[int]:
        remote = [int(ipaddress.ip_address(a)) for a in REMOTE[self.model.family]]
        return list(dict.fromkeys(self._hints(field_name) + preferred + remote))

    def _destination(self, ingress: str) -> tuple[int, str | None]:
        m = self.model
        if self.chain == "input":
            subnet = m.subnet_of(ingress)
            own = sorted(m.local, key=lambda a: not (subnet and subnet[0] <= a <= subnet[1]))
            dst = _pick(self._addresses("dst", own), lambda a: a in m.local and self._ok("dst", a))
            if dst is None:
                raise NotCovered("no local address satisfies the destination matchers")
            return dst, None
        hosts = []
        for lo, hi, _, iface in m.connected:
            if iface != ingress and hi - lo >= 2:
                # Several hosts: one of them can be an address of the router, for example a VRRP address.
                hosts += [a for a in dict.fromkeys((hi - 1, hi - 2, lo + 2, lo + 1, lo + (hi - lo) // 2)) if lo < a < hi]

        def ok(a: int) -> bool:
            egress = m.route(a)
            return (
                a not in m.local
                and egress in m.usable
                and egress != ingress
                and self._ok("out", egress)
                and self._ok("dst", a)
                and not self._is_edge(a)
            )

        dst = _pick(self._addresses("dst", hosts), ok)
        if dst is None:
            raise NotCovered("no routed destination satisfies the destination and egress matchers")
        return dst, m.route(dst)

    def _is_edge(self, address: int) -> bool:
        """The network or broadcast address of a connected IPv4 subnet."""
        if self.model.family != 4:
            return False
        return any(address in (lo, hi) for lo, hi, length, _ in self.model.connected if length < 31)

    def _source(self, ingress: str, dst: int) -> int:
        m = self.model
        subnet = m.subnet_of(ingress)
        preferred = [subnet[0] + 2, subnet[1] - 2] if subnet and subnet[1] - subnet[0] >= 6 else []
        src = _pick(
            self._addresses("src", preferred),
            lambda a: a not in m.local and a != dst and not self._is_edge(a) and self._ok("src", a),
        )
        if src is None:
            raise NotCovered("no source address satisfies the source matchers")
        return src


@dataclass
class Path:
    """The way a packet reaches a rule: the base chain and the jump rules on the way."""

    chain: str
    jumps: list[Rule]


def _paths(rules: list[Rule], chain: str, seen: tuple[str, ...] = ()) -> list[Path]:
    if chain in BASE_CHAINS:
        return [Path(chain, [])]
    paths = []
    for rule in rules:
        if rule.action == "jump" and rule.jump_target == chain and not rule.disabled and rule.chain not in seen:
            for path in _paths(rules, rule.chain, seen + (chain,)):
                paths.append(Path(path.chain, path.jumps + [rule]))
    return paths


def _address_text(family: int, value: int) -> str:
    # Not ip_address(value): it gives an IPv4 address for a value below 2**32, for example :: or ::1.
    return str(ipaddress.IPv6Address(value) if family == 6 else ipaddress.IPv4Address(value))


def _packet_json(family: int, packet: Packet) -> dict:
    return {
        "src": _address_text(family, packet.src),
        "dst": _address_text(family, packet.dst),
        "protocol": packet.protocol,
        "sport": packet.sport,
        "dport": packet.dport,
        "icmp_type": packet.icmp[0] if packet.icmp else None,
        "icmp_code": packet.icmp[1] if packet.icmp else None,
        "icmp_id": packet.icmp_id if packet.icmp else None,
        "tcp_flags": packet.tcp_flags,
        "tcp_seq": packet.tcp_seq,
        "tcp_ack": packet.tcp_ack,
        "quote": _packet_json(family, packet.quote) if packet.quote else None,
    }


def _case(rule: Rule, path: Path, variant: str, built: tuple[Packet, str | None, list[Packet]]) -> dict:
    packet, egress, setup = built
    lines = [j.line for j in path.jumps] + [rule.line]
    tag = "ip4" if rule.family == 4 else "ip6"
    return {
        "id": f"{tag}:{'>'.join(f'L{n}' for n in lines)}:{variant}",
        "rule": {"menu": rule.menu, "line": rule.line, "chain": rule.chain, "action": rule.action, "comment": rule.comment},
        "path": {"chain": path.chain, "jump_lines": [j.line for j in path.jumps]},
        "variant": variant,
        "family": rule.family,
        "state": packet.state,
        "ingress": packet.ingress,
        "route_egress": egress,
        # Packets to send before the tested packet, in order, each with its ingress interface.
        "setup": [{"ingress": o.ingress, "packet": _packet_json(rule.family, o)} for o in setup],
        "packet": _packet_json(rule.family, packet),
    }


def generate(export: Export, usable: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Return the cases and a status entry for each rule of the filter menus.

    usable: the interfaces that the probe can reach; None means all interfaces of the export.
    """
    cases, report = [], []
    for menu, family in MENUS.items():
        commands = [c for c in export.menu(menu) if c.verb == "add"]
        if not commands:
            continue
        model = build_model(export, family, usable)
        rules = [parse_rule(model, menu, c) for c in commands]
        for rule in rules:
            entry = {"menu": menu, "line": rule.line, "chain": rule.chain, "action": rule.action, "notes": []}
            report.append(entry)
            if rule.disabled:
                entry["status"] = "disabled"
                continue
            if rule.not_covered:
                entry["status"] = "not covered"
                entry["notes"].append(rule.not_covered)
                continue
            paths = _paths(rules, rule.chain)
            if not paths:
                entry["status"] = "unreachable"
                entry["notes"].append("no enabled jump from input or forward reaches the chain")
                continue
            made = missed = 0
            state_condition = next((c for c in rule.conditions if c.target == "state"), None)
            # One match case for each state that the rule accepts, or one case with the first possible state.
            states = [st for st in STATES if state_condition.matches(st)] if state_condition else [None]
            for path in paths:
                context = [c for j in path.jumps for c in j.conditions]
                if any(j.not_covered for j in path.jumps):
                    entry["notes"].append(f"jump at line {path.jumps[0].line}: not covered")
                    continue
                conditions = context + rule.conditions
                matched = 0
                first = None
                for state in states:
                    variant = "match" if state is None else f"match:{state}"
                    try:
                        built = _Builder(model, path.chain, conditions, None, len(cases)).build(state)
                    except NotCovered as e:
                        entry["notes"].append(f"{variant} case: {e}")
                        missed += 1
                        continue
                    cases.append(_case(rule, path, variant, built))
                    first = first or built
                    matched += 1
                if not matched:
                    continue
                made += 1
                misses = {}
                for condition in rule.conditions:
                    try:
                        built = _Builder(model, path.chain, conditions, condition, len(cases)).build()
                    except NotCovered as e:
                        entry["notes"].append(f"miss case for {condition.key}: {e}")
                        missed += 1
                        continue
                    misses[condition.key] = built
                    cases.append(_case(rule, path, f"miss:{condition.key}", built))
                # Each element of a list condition gets a case, because a translation can lose one element of a list,
                # for example one port of dst-port=53,123. A plain list gets a match case for each element; a negated
                # list gets a miss case for each element. The element of the first match or miss case is not repeated.
                for condition in rule.conditions:
                    kind = "miss" if condition.negated else "match"
                    done = misses.get(condition.key) if condition.negated else first
                    for index, element in enumerate(_elements(model, condition), 1):
                        if done and element.matches(_field(done, element.target)) != element.negated:
                            continue
                        variant = f"{kind}:{condition.key}#{index}"
                        narrowed = [element if c is condition else c for c in conditions]
                        try:
                            built = _Builder(
                                model, path.chain, narrowed, element if condition.negated else None, len(cases)
                            ).build()
                        except NotCovered as e:
                            entry["notes"].append(f"{variant} case: {e}")
                            missed += 1
                            continue
                        cases.append(_case(rule, path, variant, built))
                for condition in rule.conditions:
                    others = [c for c in conditions if c is not condition]
                    for suffix, edge in _upper_edges(model, condition):
                        for kind in ("match", "miss"):
                            variant = f"{kind}:{condition.key}{suffix}"
                            # A miss case of a plain condition and a match case of a negated one need a value outside.
                            want = edge.outside if (kind == "miss") != edge.negated else edge.inside
                            done = first if kind == "match" else misses.get(condition.key)
                            if not want or (done and _field(done, edge.target) == want[0]):
                                continue
                            try:
                                # The edge goes first, so that its hint comes before the hints of other conditions.
                                built = _Builder(
                                    model, path.chain, [edge] + others, edge if kind == "miss" else None, len(cases)
                                ).build()
                            except NotCovered as e:
                                entry["notes"].append(f"{variant} case: {e}")
                                continue
                            if _field(built, edge.target) != want[0]:
                                entry["notes"].append(f"{variant} case: the value at the edge is not usable")
                                continue
                            cases.append(_case(rule, path, variant, built))
            if made == 0:
                entry["status"] = "not covered"
            elif missed or made < len(paths):
                entry["status"] = "partly covered"
            else:
                entry["status"] = "covered"
    return cases, report
