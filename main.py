"""Map DNS service endpoints relationships to graph."""

import json 
import sys

from pydantic import BaseModel
import ipaddress

from models import (
    DnsServer,
    IPAddress, 
    ViewIPAddress,
    DnsView,
    ZoneType,
    Zone,
    session
)

# Iterate over DNS Views

with open(sys.argv[2], 'r') as inf:
    data = inf.read()
    config = json.reads(data)

server_ip = ipaddress.IPv4Address(sys.argv[1])
server = DnsServer(name=str(server_ip), ip_addresses=[IPAddress(address=server_ip)])


views = config['views']
for view in views:
    pass



# Test
