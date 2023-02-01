"""Map DNS service endpoints relationships to graph."""

import json 
import sys
import logging

import logger
from pydantic import BaseModel
from sqlalchemy.orm import Query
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

logger.configure()
# Iterate over DNS Views

with open(sys.argv[2], 'r') as inf:
    data = inf.read()
    config = json.loads(data)

server_ip = ipaddress.IPv4Address(sys.argv[1])
server = DnsServer(
    name=str(server_ip), 
    ip_addresses=[IPAddress(address=str(server_ip))])
print(server)

# Search for server by IP 
server_db = Query(DnsServer, session=session).filter(
    DnsServer.name==str(server_ip)).first()
logging.info(f'Server in db: {server_db}')

if not server_db:
    session.add(server)
    session.commit()
    logging.info(f'Added {server} to db')

views = config['views']
for view in views:
    logging.debug(f'DNS View: {view["view_name"]}')

