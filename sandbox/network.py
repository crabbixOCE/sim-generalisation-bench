"""Inference-only CONNECT proxy and trusted container network initialization."""

import ipaddress
import json
import os
import selectors
import socket
import socketserver
import subprocess
import sys


def proxy(connection, address, server):
    rfile = connection.makefile("rb")
    wfile = connection.makefile("wb", buffering=0)
    request = rfile.readline(8193)
    if len(request) > 8192:
        return
    fields = request.decode("ascii", errors="replace").strip().split()
    if len(fields) != 3:
        return
    method, address, _ = fields
    headers = 0
    while line := rfile.readline(8193):
        headers += len(line)
        if headers > 16384:
            return
        if line in (b"\r\n", b"\n"):
            break
    allowed = json.loads(os.environ["SIMBENCH_ALLOWED_HOSTS"])
    host, _, port = address.rpartition(":")
    if method != "CONNECT" or host not in allowed or port != "443":
        wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
        return
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = [item for item in addresses if ipaddress.ip_address(item[4][0]).is_global]
        if not addresses:
            raise OSError("No public address")
        upstream = None
        for address in addresses:
            try:
                upstream = socket.create_connection(address[4][:2], timeout=10)
                break
            except OSError:
                continue
        if upstream is None:
            raise OSError("Cannot connect to allowed host")
    except OSError:
        wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
        return
    wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
    wfile.flush()
    print(json.dumps({"connect": host}), flush=True)
    with upstream, selectors.DefaultSelector() as selector:
        selector.register(connection, selectors.EVENT_READ, upstream)
        selector.register(upstream, selectors.EVENT_READ, connection)
        while events := selector.select(timeout=600):
            for key, _ in events:
                block = key.fileobj.recv(65536)
                if not block:
                    return
                key.data.sendall(block)

if __name__ == "__main__":
    if sys.argv[1] == "lock":
        names = sys.argv[2:]
        addresses = {name: socket.gethostbyname(name) for name in names}
        # Pin only the two approved services. Disable Docker's forwarding DNS resolver.
        with open('/etc/hosts', 'a') as hosts:
            for name, address in addresses.items():
                hosts.write(f'\n{address} {name}\n')
        with open('/etc/resolv.conf', 'w') as resolver:
            resolver.write('nameserver 127.0.0.1\noptions timeout:1 attempts:1\n')
        subprocess.run(["ip", "route", "flush", "table", "main"], check=True)
        subprocess.run(["ip", "-6", "route", "flush", "table", "main"], check=True)
        for address in addresses.values():
            subprocess.run(["ip", "route", "add", f"{address}/32", "dev", "eth0"], check=True)
        os.setgroups([])
        os.setgid(1000)
        os.setuid(1000)
        os.execvp("sleep", ["sleep", "infinity"])
    elif sys.argv[1] == "proxy":
        socket.setdefaulttimeout(600)
        with socketserver.ThreadingTCPServer(("0.0.0.0", 8080), proxy) as server:
            server.daemon_threads = True
            server.serve_forever()
    else:
        raise SystemExit("Expected lock or proxy")
