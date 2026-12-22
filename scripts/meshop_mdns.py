"""Annonce meshop.local sur le réseau local par mDNS."""

from __future__ import annotations

import argparse
import socket
import struct
import sys

MDNS_ADDR = "224.0.0.251"
MDNS_PORT = 5353
NAME = "meshop.local"


def encode_name(name: str) -> bytes:
    out = bytearray()
    for label in name.rstrip(".").split("."):
        raw = label.encode("ascii")
        out.append(len(raw))
        out.extend(raw)
    out.append(0)
    return bytes(out)


def read_name(packet: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped = False
    end = offset
    hops = 0
    while hops < 20:
        hops += 1
        if offset >= len(packet):
            break
        length = packet[offset]
        if length == 0:
            if not jumped:
                end = offset + 1
            break
        if length & 0xC0 == 0xC0:
            pointer = ((length & 0x3F) << 8) | packet[offset + 1]
            if not jumped:
                end = offset + 2
            offset = pointer
            jumped = True
            continue
        offset += 1
        labels.append(packet[offset : offset + length].decode("ascii", "ignore"))
        offset += length
        if not jumped:
            end = offset
    return ".".join(labels).lower(), end


def wants_meshop(packet: bytes) -> bool:
    if len(packet) < 12:
        return False
    flags = struct.unpack("!H", packet[2:4])[0]
    if flags & 0x8000:
        return False
    count = struct.unpack("!H", packet[4:6])[0]
    offset = 12
    for _ in range(count):
        name, offset = read_name(packet, offset)
        if offset + 4 > len(packet):
            return False
        qtype, _qclass = struct.unpack("!HH", packet[offset : offset + 4])
        offset += 4
        if name == NAME and qtype in {1, 255}:
            return True
    return False


def answer(packet: bytes, address: str) -> bytes | None:
    if not wants_meshop(packet):
        return None
    transaction = packet[0:2]
    header = transaction + struct.pack("!HHHHH", 0x8400, 0, 1, 0, 0)
    record = encode_name(NAME) + struct.pack("!HHIH", 1, 0x8001, 120, 4) + socket.inet_aton(address)
    return header + record


def lan_address(explicit: str | None) -> str:
    if explicit:
        return explicit
    found: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = info[4][0]
            if address.startswith("127.") or address.startswith("169.254."):
                continue
            found.append(address)
    except OSError:
        found = []
    for prefix in ("192.168.", "10."):
        for address in found:
            if address.startswith(prefix):
                return address
    for address in found:
        parts = address.split(".")
        if len(parts) == 4 and parts[0] == "172" and 16 <= int(parts[1]) <= 31:
            if address.startswith("172.30."):
                continue
            return address
    if found:
        return found[0]
    raise SystemExit("Aucune adresse IPv4 de réseau local.")


def serve(address: str) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", MDNS_PORT))
    membership = socket.inet_aton(MDNS_ADDR) + socket.inet_aton("0.0.0.0")
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    print(f"mDNS {NAME} -> {address}", flush=True)
    while True:
        packet, _source = sock.recvfrom(2048)
        reply = answer(packet, address)
        if reply:
            sock.sendto(reply, (MDNS_ADDR, MDNS_PORT))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--address", default="")
    args = parser.parse_args()
    serve(lan_address(args.address or None))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
