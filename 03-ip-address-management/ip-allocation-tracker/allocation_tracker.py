"""Track allocated networks and derive free aligned blocks."""

from ipaddress import IPv4Network, collapse_addresses, ip_network


def analyze_allocations(parent_cidr: str, allocations: list[dict]) -> dict:
    parent = ip_network(parent_cidr)
    if not isinstance(parent, IPv4Network):
        raise ValueError("only IPv4 networks are supported")
    parsed = []
    for item in allocations:
        network = ip_network(item["cidr"])
        if network != ip_network(item["cidr"], strict=True):
            raise ValueError(f"allocation is not aligned: {item['cidr']}")
        if not network.subnet_of(parent):
            raise ValueError(f"allocation is outside parent: {item['cidr']}")
        parsed.append((item["name"], network))
    overlaps = [
        {"first": left[0], "second": right[0], "intersection": str(_intersection(left[1], right[1]))}
        for index, left in enumerate(parsed)
        for right in parsed[index + 1 :]
        if left[1].overlaps(right[1])
    ]
    free = [parent]
    for allocated in collapse_addresses(network for _, network in parsed):
        next_free = []
        for block in free:
            if allocated.subnet_of(block):
                next_free.extend(block.address_exclude(allocated))
            elif not block.overlaps(allocated):
                next_free.append(block)
        free = next_free
    free.sort(key=lambda network: (int(network.network_address), network.prefixlen))
    return {
        "parent": str(parent),
        "allocations": len(parsed),
        "overlaps": overlaps,
        "free_blocks": [str(network) for network in free],
        "summary": {"overlap_pairs": len(overlaps), "free_blocks": len(free),
                    "free_addresses": sum(network.num_addresses for network in free)},
    }


def _intersection(left: IPv4Network, right: IPv4Network) -> IPv4Network:
    return left if left.subnet_of(right) else right
