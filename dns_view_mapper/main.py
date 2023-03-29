"""Map DNS service endpoints relationships to graph."""
import argparse
import ipaddress
import json
import logging
import os

from pydantic import BaseModel
from sqlalchemy.orm import Query
from typing import Any

import logger
from models import (
    DnsServer,
    IPAddress,
    ViewIPAddress,
    ViewNetwork,
    DnsView,
    ZoneType,
    Zone,
    session,
    IPType,
    ZoneIPAddress
)

logger.configure()


class Acl(BaseModel):
    """DNS view ACL mapping."""

    name: str
    network: list[ipaddress.IPv4Network]

class ViewIP(BaseModel):
    """DNS View IP Address mapping"""
    destination: list[ipaddress.IPv4Address] = []
    client: list[ipaddress.IPv4Address] = []
    destination_net: list[ipaddress.IPv4Address] = []
    client_net: list[ipaddress.IPv4Address] = []


class LoadConfig:
    """
    Class LoadConfig to load configuration
    """
    self.acls: dict[str, Acl]
    def __init__(self, 
            server_ip: str,
            server_name: str,
            file_name: str
            ):
        """
        Configuration load
        """
        self.server_ip = server_ip
        self.file_name = file_name
        self.server_name = server_name
        # Attempt to load data from file
        if not os.path.isfile(file_name):
            raise FileNotFoundError(f'Not found: {file_name}')
        else:
            try:
                with open(file_name, 'r') as inf:
                    self.json = inf.read()
            except Exception as e:
                msg = f'Error reading {file_name}: e'
                raise Exception(msg)
            self.data = json.loads(self.json)

    def map_view_acl(self, acls: list[dict[str, Any]]) -> dict[str, Acl]:
        """

        Parameters
        ----------
        acls : DNS View ACLs returned in bind9parser format

        Returns
        -------
        ACL definitions
        """
        results: dict[str, Acl] = {}
        for acl in acls:
            rec = Acl(name=acl['acl_name'], network=[])
            for addr in acl['aml_series'][0]['aml']:
                addr_str = f"{addr['ip4_addr']}/{addr['prefix']}"
                rec.network.append(ipaddress.IPv4Network(addr_str))
            results[rec.name] = rec
        self.acls = results
        return results

    def map_view_ip_addresses(self, view: dict[str, Any]) -> ViewIP:
        """

        Parameters
        ----------
        view: DNS View dictionary from bind9 parser

        Returns
        -------
        DNS View IP Mappings with ACLs resolved
        """
        view_ip_mapping = ViewIP()
        # Get view IP Addresses
        if view.get('match_destinations') is not None:
            ips_values = view['match_destinations']['aml']
        else:
            ips_values = []

        for apl in ips_values:
            if 'ip4_addr' in apl.keys():
                # By IP Addresses
                view_ip_mapping.destination.append(
                    ipaddress.IPv4Address(apl['ip4_addr'])
                )
            elif 'acl_name' in apl.keys():
                # By ACLs - get ACL by name
                acl = self.acls.get(apl['acl_name'])
                view_ip_mapping.destination_net += acl.network
        return view_ip_mapping

    def view_add_or_update(self, view):
        """

        Parameters
        ----------
        view: bind9-parser DNS view

        Returns
        -------
        DNS View ID from database
        """
        view_name = view['view_name'].strip('"')
        # Check if the view exists in database
        query = Query(DnsView, session=session).filter(
            (DnsView.server_id == server_db.id) &
            (DnsView.name == view_name)
        )
        view_db = query.one_or_none()
        if not view_db:
            view_db = DnsView(
                name=view_name,
                server_id=server_db.id)
            session.add(view_db)
            session.commit()
            logging.info(f'Added DNS View: {view_db}')
        else:
            logging.debug(f'Found DNS Vew: {view_db}')

        view_id = view_db.id
        return view_id

    def view_map_ip_addresses(self, view_id: int, view_ip: ViewIP):
        # Destination IPs
        for ipv4 in view_ip.destination:
            # Check if IP Exists in database:
            query = Query(ViewIPAddress, session=session).filter(
                ViewIPAddress.view_id == view_id,
                ViewIPAddress.address_type == IPType.destination,
                ViewIPAddress.address == str(ipv4)
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPAddress(
                    view_id=view_id,
                    address_type=IPType.destination,
                    address=str(ipv4)
                )
                logging.info(f'Adding destination IP: {view_ip_db}')
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Client IP s
        for ipv4 in view_ip.client:
            # Check if IP Exists in database:
            query = Query(ViewIPAddress, session=session).filter(
                ViewIPAddress.view_id == view_id,
                ViewIPAddress.address_type == IPType.client,
                ViewIPAddress.address == str(ipv4)
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPAddress(
                    view_id=view_id,
                    address_type=IPType.client,
                    address=str(ipv4)
                )
                logging.info(f'Adding client IP: {view_ip_db}')
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Destination networks
        for ipv4 in view_ip.destination_net:
            # Check if IP Exists in database:
            query = Query(ViewIPNetwork, session=session).filter(
                ViewIPNetwork.view_id == view_id,
                ViewIPNetwork.address_type == IPType.destination,
                ViewIPNetwork.address == str(ipv4)
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPNetwork(
                    view_id=view_id,
                    address_type=IPType.destination,
                    address=str(ipv4)
                )
                logging.info(f'Adding destination Network: {view_ip_db}')
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Client networks
        for ipv4 in view_ip.client_net:
            # Check if IP Exists in database:
            query = Query(ViewIPNetwork, session=session).filter(
                ViewIPNetwork.view_id == view_id,
                ViewIPNetwork.address_type == IPType.client,
                ViewIPNetwork.address == str(ipv4)
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPNetwork(
                    view_id=view_id,
                    address_type=IPType.client,
                    address=str(ipv4)
                )
                logging.info(f'Adding client Network: {view_ip_db}')
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)
    def process(self):
        """ Orchestrate data processing."""

        config = self.data

        server_ip = ipaddress.IPv4Address(self.server_ip)

        server_db = LoadConfig.create_or_update_server(
                server_ip, self.server_name)

        views = config['views']
        acls = self.map_view_acl(config.get('acl'))
        logging.info(acls)

        for view in views:
            logging.debug(f'Processing DNS View: {view["view_name"]}')
            view_ip = self.map_view_ip_addresses(view)
            logging.debug(f'Destination ips: {view_ip}')
            view_id = self.view_add_or_update(view)

            # Map IP Addresses to DNS View in database
            # TODO: replace destination_ips with view_ip class
            self.view_map_ip_addresses(view_id, view_ip)


            # Process DNS zones per view
            view_zones = view['zones']
            for zone in view_zones:
                zone_name = zone['zone_name']
                zone_type_str = zone['type']
                try: 
                    zone_type = getattr(ZoneType, zone_type_str)
                except Exception as e:
                    msg = f'Undefined zone type: {zone_type_str} returned error {e}'\
                          f', zone data: {zone}'
                    logging.error(msg)
                    raise ValueError(msg)
                
                # Create zone if it does not exist
                zone_db = LoadConfig.create_or_update_zone(
                    zone_name, 
                    zone_type, 
                    view_id)
                # Each zone contains information on servers
                # Create missing servers and IPs based on zone 
                # parsing results
                if zone_type == ZoneType.forward:
                    forwarders: str = []
                    # Get forwarders
                    forwarders_ips = zone['forwarders']['forwarder']
                    for f_ip in forwarders_ips:
                        # Create servers if they don't exists
                        ipv4_str = f_ip['ip_addr']
                        forwarder = LoadConfig.update_zone_forwarders(
                                zone_db.id, f_ip['ip_addr'])

    @staticmethod
    def create_or_update_server(
            server_ip: ipaddress.IPv4Address,
            name: str):
        """Create or update server in database."""

        # Search for server by IP 
        server_db = Query(DnsServer, session=session).filter(
            DnsServer.name==name).first()
        logging.info(f'Server in db: {server_db}')

        if not server_db:
            server = DnsServer(
            name=name, 
            ip_addresses=[IPAddress(address=str(server_ip))])
            
            session.add(server)
            session.commit()
            logging.info(f'Added {server} to db')
            server_db = Query(DnsServer, session=session).filter(
                DnsServer.name==str(server_ip)).first()
            logging.info(server_db)
        return server_db

    @staticmethod
    def create_or_update_zone(
            name: str, 
            zone_type: ZoneType, 
            dns_view_id: int):
        """Create or update zone."""
        query = Query(Zone, session=session).filter(
            (Zone.dns_view_id == dns_view_id) &
            (Zone.zone_type == zone_type.value) &
            (Zone.name == name)
        )
        zone_db = query.one_or_none()
        if not zone_db:
            zone = Zone(
                dns_view_id = dns_view_id,
                zone_type = zone_type.value,
                name=name
            )
            session.add(zone)
            session.commit()
            zone_db = zone
        logging.info(f'Zone: {zone_db}')
        return zone_db

    @staticmethod
    def update_zone_forwarders(zone_id: int, forwarder_ip: str):
        """For given zone_id, add forwarder IPs."""

        # zone_db = Query(Zone, session=session).get(zone_id)
        f_ip_db = Query(ZoneIPAddress, session=session).filter(
            (ZoneIPAddress.zone_id == zone_id) &
            (ZoneIPAddress.address == forwarder_ip)
        ).one_or_none()
        if not f_ip_db:
            f_ip = ZoneIPAddress(
                address = forwarder_ip,
                zone_id=zone_id,
                type=IPType.forwarder
            )
            session.add(f_ip)
            session.commit()
            f_ip_db = f_ip
            logging.info(f'Added forwarder IP: {f_ip_db}')
        else:
            logging.info(f'Found forwarder IP: {f_ip_db}')
        return f_ip_db


# with open(sys.argv[2], 'r') as inf:
#     data = inf.read()
#     config = json.loads(data)
# 
# server_ip = ipaddress.IPv4Address(sys.argv[1])
# 
# server_db = create_or_update_server(server_ip, str(server_ip))
# views = config['views']
# for view in views:
#     logging.debug(f'Processing DNS View: {view["view_name"]}')
#     view_name = view['view_name'].strip('"')
# 
#     # Get view IP Addresses
#     ips_values = view['match_destinations']['aml']
#     destination_ips = [s['ip4_addr'] for s in ips_values]
#     logging.debug(f'Destination ips: {destination_ips}')
# 
#     # Check if the view exists in database
#     query = Query(DnsView, session=session).filter(
#         (DnsView.server_id == server_db.id) &
#         (DnsView.name == view_name)
#     )
#     view_db = query.one_or_none()
#     if not view_db:
#         view_db = DnsView(
#             name=view_name, 
#             server_id = server_db.id)
#         session.add(view_db)
#         session.commit()
#         logging.info(f'Added DNS View: {view_db}')
#     else: 
#         logging.debug(f'Found DNS Vew: {view_db}')
# 
#     # Map IP Addresses to DNS View in database
#     view_id = view_db.id
# 
#     for address_str in destination_ips:
#         ipv4 = ipaddress.IPv4Address(address_str)
# 
#         # Check if IP Exists in database: 
#         query = Query(ViewIPAddress, session=session).filter(
#             ViewIPAddress.view_id == view_id, 
#             ViewIPAddress.address_type==IPType.destination,
#             ViewIPAddress.address==str(ipv4)
#         )
#         ip_db = query.one_or_none()
#         if not ip_db:
#             view_ip = ViewIPAddress(
#             view_id = view_id, 
#             address_type=IPType.destination,
#             address=str(ipv4)
#             )
#             logging.info(f'Adding IP: {view_ip}')
#             session.add(view_ip)
#             session.commit()
#             ip_db = view_ip
#         logging.debug(ip_db)
# 
#     # Process DNS zones per view
#     view_zones = view['zones']
#     for zone in view_zones:
#         zone_name = zone['zone_name']
#         zone_type_str = zone['type']
#         try: 
#             zone_type = getattr(ZoneType, zone_type_str)
#         except Exception as e:
#             msg = f'Undefined zone type: {zone_type_str} returned error {e}'\
#                   f', zone data: {zone}'
#             logging.error(msg)
#             raise ValueError(msg)
#         
#         # Create zone if it does not exist
#         zone_db = create_or_update_zone(
#             zone_name, 
#             zone_type, 
#             view_id)
#         # Each zone contains information on servers
#         # Create missing servers and IPs based on zone 
#         # parsing results
#         if zone_type == ZoneType.forward:
#             forwarders: str = []
#             # Get forwarders
#             forwarders_ips = zone['forwarders']['forwarder']
#             for f_ip in forwarders_ips:
#                 # Create servers if they don't exists
#                 ipv4_str = f_ip['ip_addr']
#                 forwarder = update_zone_forwarders(zone_db.id, f_ip['ip_addr'])


class Renderer:
    """
    Class Renderer - renders graph per DNS view
    """

    def __init__(self, 
            session: session) -> None:
        """
        Consturctor of Renderer Class
        """
        self.session = session


    @staticmethod
    def visualize_results(
            view_ids: list = [],
            server_ip: str = '') -> None:
        """ 
        Static method visualize_results - Visualize results
            depending on provided list of views. If no view
            was provided, iterates over all views in db.
        """

        server_ip = ipaddress.IPv4Address(server_ip)
        server_db = LoadConfig.create_or_update_server(
                server_ip, str(server_ip))

        views: list() = []
        if view_ids:
            for view_id in view_ids:
                query = Query(DnsView, session=session).filter(
                        (DnsView.server_id == server_db.id) &
                        (DnsView.id == view_id)
                    )
                views.append(query.one_or_none())
        else:
            views = Query(DnsView, session=session).all()

        result = []
        header = """<html>
        <body>
        <pre class="mermaid">"""
        result.append( header)
        result.append("%%{init: { 'theme':'dark', 'maxTextSize' : 999999999999 } }%%")
        result.append( '\n   flowchart LR')

        # Add servers to view
        servers = Query(DnsServer, session=session).all()
        for server in servers:
            result.append(f'dns_server_{server.id}[{server.name}]')


        for view in views:
            # Mermaid graph DNS view
            view_uid = f'dns_view_{view.id}'
            view_name = view_uid + f'[{view.name}]'
            result.append( str(view_name))
            result.append(f'dns_server_{view.server_id} --> {view_uid}')

            # Forwarded box
            view_forwarded_uid = f'forwarded_{view_uid}'
            result.append( view_forwarded_uid)

            # Authoritative zones node
            view_authoritative_uid = f'authoritative_{view_uid}'
            result.append(view_authoritative_uid)
    
            # Arrow
            result.append( f'{view_uid} --> {view_forwarded_uid}')
            result.append( f'{view_uid} --> {view_authoritative_uid}')

            # Get all zones of the view
            zones_f = Query(Zone, session).filter(
                (Zone.dns_view_id==view.id) &
                (Zone.zone_type == ZoneType.forward)
                ).all()
            for zone in zones_f:
                f_ips = Query(ZoneIPAddress, session).filter(
                    (ZoneIPAddress.type == IPType.forwarder) &
                    (ZoneIPAddress.zone_id==zone.id)
                    ).all()
                zone_uid = f'dns_zone_forward_{zone.id}'
                zone_name = zone_uid + f'[{zone.name}]'

                result.append( zone_name)
                result.append( f'{view_forwarded_uid} --> {zone_uid}')
                for f_ip in f_ips:
                    f_ip_uid = f'forwarder_ip_{f_ip.address.replace(".", "_")}'
                    result.append( f'{zone_uid} --> {f_ip_uid}')


        footer = """</pre>
<script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@9/dist/mermaid.esm.min.mjs';
mermaid.initialize({ startOnLoad: true, maxTextSize: 5e8 });
</script>
</body>
</html>
"""
        result.append(footer)
        print('\n'.join(result))

        with open('graph.html', 'w') as outf:
            outf.write('\n'.join(result))

    @staticmethod
    def visualize_results_without_domains(
            view_ids: list = [],
            server_ip: str = '') -> None:
        """ 
        Static method visualize_results without domains in.
            - Visualize results not including domains nodes
            depending on provided list of views. If no view
            was provided, iterates over all views in db.
        """

        server_ip = ipaddress.IPv4Address(server_ip)
        server_db = LoadConfig.create_or_update_server(
                server_ip, str(server_ip))

        views: list() = []
        if view_ids:
            for view_id in view_ids:
                query = Query(DnsView, session=session).filter(
                        (DnsView.server_id == server_db.id) &
                        (DnsView.id == view_id)
                    )
                views.append(query.one_or_none())
        else:
            views = Query(DnsView, session=session).all()

        result = []
        header = """<html>
        <body>
        <pre class="mermaid">"""
        result.append( header)
        result.append("%%{init: { 'theme':'dark', 'maxTextSize' : 999999999999 } }%%")
        result.append( '\n   flowchart LR')
        # Add servers to view
        servers = Query(DnsServer, session=session).all()
        for server in servers:
            result.append(f'dns_server_{server.id}[{server.name}]')

        for view in views:
            # Mermaid graph DNS view
            view_uid = f'dns_view_{view.id}'
            view_name = view_uid + f'[{view.name}]'
            result.append(str(view_name))
            result.append(f'dns_server_{view.server_id} --> {view_uid}')
            # Forwarded box
            view_forwarded_uid = f'forwarded_{view_uid}'
            result.append(view_forwarded_uid)
    
            # Arrow
            result.append( f'{view_uid} --> {view_forwarded_uid}')

            # Get all zones of the view
            zones = Query(Zone, session).filter(Zone.dns_view_id==view.id).all()

            for zone in zones:
                f_ips = Query(ZoneIPAddress, session).filter(
                    (ZoneIPAddress.type == IPType.forwarder) &
                    (ZoneIPAddress.zone_id==zone.id)
                    ).all()
                zone_uid = f'dns_zone_forward_{zone.id}'
                zone_name = zone_uid + f'[{zone.name}]'

                # result.append(zone_name)
                # result.append(f'{view_forwarded_uid} --> {zone_uid}')
                #result.append(f'{view_forwarded_uid} --> {f_ip_uid}')
                for f_ip in f_ips:
                    f_ip_uid = f'forwarder_ip_{f_ip.address.replace(".", "_")}'
                    # result.append( f'{zone_uid} --> {f_ip_uid}')
                    if f'{view_forwarded_uid} --> {f_ip_uid}' not in result:
                        result.append(f'{view_forwarded_uid} --> {f_ip_uid}')

        footer = """</pre>
<script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@9/dist/mermaid.esm.min.mjs';
mermaid.initialize({ startOnLoad: true, maxTextSize: 5e8 });
</script>
</body>
</html>
"""
        result.append(footer)
        print('\n'.join(result))

        with open('graph-min.html', 'w') as outf:
            outf.write('\n'.join(result))


if __name__ == "__main__":
    # directory_path = sys.argv[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("-file", help="JSON file name with BIND configuration dump")
    parser.add_argument("-server_ip", help="IP Address of the server")
    parser.add_argument("-server_name", help="Server DNS name")
    args = parser.parse_args()

    # files_list = glob.glob(os.path.join(directory_path, '*.json'))
    config = LoadConfig(args.server_ip, args.server_name, args.file)
    config.process()
