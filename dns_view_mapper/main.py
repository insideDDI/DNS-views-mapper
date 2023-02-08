"""Map DNS service endpoints relationships to graph."""

import json 
import sys
import logging
import logger
import ipaddress
from pydantic import BaseModel
from sqlalchemy.orm import Query
from jinja2 import Template, Environment, FileSystemLoader
import ipaddress

from models import (
    DnsServer,
    IPAddress, 
    ViewIPAddress,
    DnsView,
    ZoneType,
    Zone,
    session,
    IPType,
    ZoneIPAddress
)

logger.configure()


class LoadConfig:
    """
    Class LoadConfig to load configuration
    """

    def __init__(self):
        """
        Configuration load initializer
        """
        self.session = session
        self.server_ip: ipaddress.IPv4Address
        self.server_db: str

    def bind_process(self,
            server_ip: str = '', 
            file_name: str = ''
            ) -> None:
        """
        File processing method (executes next methods related to
            file processing - bind_view, bind_zone.
        """
        
        # File config process
        if not server_ip:
            raise Exception('Server IP address missing, eg. 10.0.2.10')
        if not file_name:
            raise Exception('Upload file missing, eg. 10.142.144.25.json')
        with open(file_name, 'r') as inf:
            data = inf.read()
            config = json.loads(data)

        # setting server_ip and server_db attributes
        self.server_ip = ipaddress.IPv4Address(server_ip)
        self.server_db = self.create_or_update_server(
                server_ip, str(server_ip))
        
        # Execute bind_views to process view data
        views = config['views']
        self.bind_view(views)

    def bind_view(self, views) -> None:
        """
        Method for processing view 
        """
        for view in views:
            logging.debug(f'Processing DNS View: {view["view_name"]}')
            view_name = view['view_name'].strip('"')

            # Get view IP Addresses
            ips_values = view['match_destinations']['aml']

            destination_ips = []
            for apl in ips_values:
                if 'ip4_addr' in apl.keys():
                    # By IP Addresses
                    destination_ips.append(apl['ip4_addr'])
                elif 'acl_name' in apl.keys():
                    # By ACLs
                    raise ValueError('ACLs not yet supported')

            logging.debug(f'Destination ips: {destination_ips}')

            # Check if the view exists in database
            query = Query(DnsView, session=self.session).filter(
                (DnsView.server_id == self.server_db.id) &
                (DnsView.name == view_name)
            )
            view_db = query.one_or_none()
            if not view_db:
                view_db = DnsView(
                    name=view_name, 
                    server_id = self.server_db.id)
                self.session.add(view_db)
                self.session.commit()
                logging.info(f'Added DNS View: {view_db}')
            else: 
                logging.debug(f'Found DNS Vew: {view_db}')

            # Map IP Addresses to DNS View in database
            view_id = view_db.id

            for address_str in destination_ips:
                ipv4 = ipaddress.IPv4Address(address_str)

                # Check if IP Exists in database: 
                query = Query(ViewIPAddress, session=self.session).filter(
                    ViewIPAddress.view_id == view_id, 
                    ViewIPAddress.address_type==IPType.destination,
                    ViewIPAddress.address==str(ipv4)
                )
                ip_db = query.one_or_none()
                if not ip_db:
                    view_ip = ViewIPAddress(
                    view_id = view_id, 
                    address_type=IPType.destination,
                    address=str(ipv4)
                    )
                    logging.info(f'Adding IP: {view_ip}')
                    self.session.add(view_ip)
                    self.session.commit()
                    ip_db = view_ip
                logging.debug(ip_db)

            # Process DNS zones per view
            view_zones = view['zones']
            self.bind_zone(view_zones, view_id)

    def bind_zone(self, 
            view_zones,
            view_id) -> None:
        """
        Method for processing zone. Process zones per view.
        """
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
            zone_db = self.create_or_update_zone(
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
                    forwarder = self.update_zone_forwarders(
                            zone_db.id, f_ip['ip_addr'])
        
    def create_or_update_server(
            self,
            server_ip: ipaddress.IPv4Address,
            name: str) -> DnsServer:
        """Create or update server in database."""

        # Search for server by IP 
        server_db = Query(DnsServer, session=self.session).filter(
            DnsServer.name==name).first()
        logging.info(f'Server in db: {server_db}')

        if not server_db:
            server = DnsServer(
            name=name, 
            ip_addresses=[IPAddress(address=str(server_ip))])
            
            self.session.add(server)
            self.session.commit()
            logging.info(f'Added {server} to db')
            server_db = Query(DnsServer, session=self.session).filter(
                DnsServer.name==str(server_ip)).first()
            logging.info(server_db)
        with open("type.txt", "a") as fa:
            fa.write("Server_db: " + str(type(server_db)))
        return server_db

    def create_or_update_zone(
            self,
            name: str, 
            zone_type: ZoneType, 
            dns_view_id: int) -> Zone:
        """Create or update zone."""
        query = Query(Zone, session=self.session).filter(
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
            self.session.add(zone)
            self.session.commit()
            zone_db = zone
        logging.info(f'Zone: {zone_db}')
        with open("type.txt", "a") as fa:
            fa.write("zone_db: " + str(type(zone_db)))
        return zone_db

    def update_zone_forwarders(
            self,
            zone_id: int,
            forwarder_ip: str) -> ZoneIPAddress:
        """For given zone_id, add forwarder IPs."""

        # zone_db = Query(Zone, session=session).get(zone_id)
        f_ip_db = Query(ZoneIPAddress, session=self.session).filter(
            (ZoneIPAddress.zone_id == zone_id) &
            (ZoneIPAddress.address == forwarder_ip)
        ).one_or_none()
        if not f_ip_db:
            f_ip = ZoneIPAddress(
                address = forwarder_ip,
                zone_id=zone_id,
                type=IPType.forwarder
            )
            self.session.add(f_ip)
            self.session.commit()
            f_ip_db = f_ip
            logging.info(f'Added forwarder IP: {f_ip_db}')
        else:
            logging.info(f'Found forwarder IP: {f_ip_db}')
        with open("type.txt", "a") as fa:
            fa.write("f_ip_db: " + str(type(f_ip_db)))
        return f_ip_db


class Renderer:
    """
    Class Renderer - renders graph per DNS view
    """
    _template: str = ''

    def __init__(self, 
            server_ip: ipaddress.IPv4Address) -> None:
        """
        Consturctor of Renderer Class
        """
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session

        engine = create_engine('sqlite:///database.db')
        self.session=Session(engine)
        self.server_ip: ipaddress.IPv4Address
        self.server_db: str

        # Load Jinja templates
        _jinja_environment = Environment(loader=FileSystemLoader('templates'))
        Renderer._template = _jinja_environment.get_template('base.html')

        self.server_ip = server_ip
        self.server_db = self._server(
                self.server_ip, str(self.server_ip))

    def _server(
        self,
        server_ip: ipaddress.IPv4Address,
        name: str) -> DnsServer:
        """
        Update server in database.
        """

        # Search for server by IP 
        server_db = Query(DnsServer, session=self.session).filter(
            DnsServer.name==name).first()
        logging.info(f'Server in db: {server_db}')

        return server_db

    def renderer_decorator(decored_function):
        def internal(self, view_ids: list = []) -> None:
            """
            Method visualize_results - Visualize results
                depending on provided list of views. If no view
                was provided, iterates over all views in db.
            """

            views: list() = []
            if view_ids:
                for view_id in view_ids:
                    query = Query(DnsView, session=self.session).filter(
                            (DnsView.server_id == self.server_db.id) &
                            (DnsView.id == view_id)
                        )
                    views.append(query.one_or_none())
            else:
                views = Query(DnsView, session=self.session).all()

            result = []
            # Add servers to view
            servers = Query(DnsServer, session=self.session).all()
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

                # Authoritative zones node
                view_authoritative_uid = f'authoritative_{view_uid}'
                result.append(view_authoritative_uid)

                # Arrow
                if decored_function.__name__ == "visualize_results_without_domains":
                    result.append( f'{view_uid} --> {view_forwarded_uid}')
                    result.append( f'{view_uid} --> {view_authoritative_uid}')
                if decored_function.__name__ == "visualize_results":
                    result.append( f'{view_uid} --> {view_forwarded_uid}')
                    result.append( f'{view_uid} --> {view_authoritative_uid}')

                # Get all zones of the view
                zones_f = Query(Zone, self.session).filter(
                    (Zone.dns_view_id==view.id) &
                    (Zone.zone_type == ZoneType.forward)
                    ).all()

                for zone in zones_f:
                    f_ips = Query(ZoneIPAddress, self.session).filter(
                        (ZoneIPAddress.type == IPType.forwarder) &
                        (ZoneIPAddress.zone_id==zone.id)
                        ).all()
                    zone_uid = f'dns_zone_forward_{zone.id}'
                    zone_name = zone_uid + f'[{zone.name}]'
                    
                    if decored_function.__name__ == "visualize_results_without_domains":
                        pass
                    if decored_function.__name__ == "visualize_results":
                        result.append(zone_name)
                        result.append(f'{view_forwarded_uid} --> {zone_uid}')
                    
                    for f_ip in f_ips:
                        f_ip_uid = f'forwarder_ip_{f_ip.address.replace(".", "_")}'
                        if decored_function.__name__ == "visualize_results_without_domains":
                            if f'{view_forwarded_uid} --> {f_ip_uid}' not in result:
                                result.append(f'{view_forwarded_uid} --> {f_ip_uid}')
                        if decored_function.__name__ == "visualize_results":
                            result.append( f'{zone_uid} --> {f_ip_uid}')

            # Jinja2 template render
            output = Renderer._template.render(results=result)

            print(output)
            if decored_function.__name__ == "visualize_results_without_domains":
                html_name = 'graph-min.html'
            if decored_function.__name__ == "visualize_results":
                html_name = 'graph.html'

            with open(html_name, 'w') as outf:
                outf.write(output)
        return internal

    @renderer_decorator
    def visualize_results_without_domains(
            self,
            view_ids: list = [],
            ) -> None:
        pass

    @renderer_decorator
    def visualize_results(self, view_ids: list = []) -> None:
        pass


if __name__ == "__main__":

    # TEST Loading config from file
    # config_db = LoadConfig()
    # config_db.bind_process(sys.argv[1], sys.argv[2])

    # TEST Rebder Executing 
    renderObject = Renderer(sys.argv[1])
    renderObject.visualize_results()
    renderObject.visualize_results_without_domains()
