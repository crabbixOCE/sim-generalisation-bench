#!/usr/bin/env python3
"""Public HTTP client. No simulation code or private settings."""
import argparse
import json
import urllib.error
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument('controls', nargs='?')
parser.add_argument('--status', action='store_true')
args = parser.parse_args()
if not args.status and args.controls is None:
    parser.error('Supply a JSON controls object or --status')
request = urllib.request.Request('http://world:8081/' + ('status' if args.status else 'probe'),
                                 data=None if args.status else args.controls.encode())
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=300) as response:
        print(response.read().decode())
except urllib.error.HTTPError as error:
    print(error.read().decode())
    raise SystemExit(1)
