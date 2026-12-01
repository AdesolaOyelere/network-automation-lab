"""Plan VLSM allocations around reserved address blocks."""

from ipaddress import IPv4Network, ip_network
from math import ceil, log2


def required_prefix(hosts: int) -> int:
    if hosts < 1:
        raise ValueError("host requirement must be positive")
    size = 2 ** ceil(log2(hosts + 2))
    return 32 - int(log2(max(size, 4)))


def plan_vlsm(parent_cidr: str, requirements: list[dict], reserved_cidrs: list[str] | None = None) -> dict:
    parent = ip_network(parent_cidr)
    if not isinstance(parent, IPv4Network):
        raise ValueError("only IPv4 networks are supported")
    names = [item["name"] for item in requirements]
    if len(names) != len(set(names)):
        raise ValueError("requirement names must be unique")
    free = [parent]
    reserved = sorted((ip_network(cidr) for cidr in reserved_cidrs or []), key=lambda net: int(net.network_address))
    if any(left.overlaps(right) for index, left in enumerate(reserved) for right in reserved[index + 1 :]):
        raise ValueError("reserved blocks must not overlap")
    for network in reserved:
        if not network.subnet_of(parent):
            raise ValueError(f"reserved block outside parent: {network}")
        free = _subtract(free, network)
    planned = []
    ordered = sorted(requirements, key=lambda item: (-item["hosts"], item["name"]))
    for item in ordered:
        prefix = required_prefix(item["hosts"])
        candidate = _first_fit(free, prefix)
        if candidate is None:
            raise ValueError(f"insufficient space for {item['name']} ({item['hosts']} hosts)")
        free = _subtract(free, candidate)
        planned.append({"name": item["name"], "requested_hosts": item["hosts"],
                        "cidr": str(candidate), "usable_hosts": candidate.num_addresses - 2,
                        "first_host": str(candidate.network_address + 1),
                        "last_host": str(candidate.broadcast_address - 1)})
    free.sort(key=lambda net: (int(net.network_address), net.prefixlen))
    return {"parent": str(parent), "reserved": [str(net) for net in reserved],
            "allocations": planned, "free_blocks": [str(net) for net in free],
            "summary": {"requirements": len(planned),
                        "allocated_addresses": sum(ip_network(item["cidr"]).num_addresses for item in planned),
                        "free_addresses": sum(net.num_addresses for net in free)}}


def _first_fit(free: list[IPv4Network], prefix: int) -> IPv4Network | None:
    for block in sorted(free, key=lambda net: int(net.network_address)):
        if block.prefixlen <= prefix:
            return block if block.prefixlen == prefix else next(block.subnets(new_prefix=prefix))
    return None


def _subtract(blocks: list[IPv4Network], used: IPv4Network) -> list[IPv4Network]:
    result = []
    for block in blocks:
        if used.subnet_of(block):
            result.extend(block.address_exclude(used))
        elif not block.overlaps(used):
            result.append(block)
    return result
