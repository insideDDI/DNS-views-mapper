import logging
from unittest import TestCase
from ipaddress import IPv4Address, IPv6Address

ADDRESSES = [
    IPv4Address('172.20.116.11'),
    IPv6Address('dead:cafe::1')]

from main import (
    ConfigLoader,
    BindDataLoader
)


class TestLoadConfig(TestCase):
    def test_process(self):
        loader = ConfigLoader(
            ADDRESSES,
            'carz1001.ppprivmgmt.intraxa',
            '/home/lukas/Documents/dev/axa/Downloads/results/carz1001_dns'
            '-named_flat.conf-named.json')
        loader.process()

HOSTNAMES_SINGLE_FQDN = "srv001 srv003 srv001.hostname.com"
HOSTNAMES_MULTI_FQDN = "srv001 srv003 srv001.hostname.com srv002.host.com"
HOSTNAMES_NO_FQDN = "srv001 srv003"

IPROUTE = """
default via 192.168.5.1 dev br0 proto static 
10.0.0.0/16 via 192.168.5.2 dev br0 proto zebra metric 20 
10.8.0.0/24 via 10.8.0.5 dev tun0 
10.8.0.5 dev tun0 proto kernel scope link src 10.8.0.6 
10.9.0.0/30 dev gre1 proto kernel scope link src 10.9.0.2 
10.11.1.0/24 via 192.168.5.2 dev br0 proto zebra metric 20 
10.20.10.0/24 via 192.168.5.2 dev br0 proto zebra metric 20 
10.120.0.0/24 via 10.8.0.5 dev tun0 
10.248.0.3 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.4 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.5 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.6 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.7 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.8 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.10 via 192.168.5.2 dev br0 proto zebra metric 20 
10.248.0.11 via 192.168.5.2 dev br0 proto zebra metric 20 
10.250.0.1 via 10.8.0.5 dev tun0 
172.17.0.0/16 dev docker0 proto kernel scope link src 172.17.0.1 linkdown 
172.18.0.0/16 dev br-c61dbb3f916c proto kernel scope link src 172.18.0.1 
172.18.44.0/24 dev vlan20 proto kernel scope link src 172.18.44.10 
172.18.45.0/24 dev vlan30 proto kernel scope link src 172.18.45.10 
172.19.0.0/16 dev br-0c79d118cf45 proto kernel scope link src 172.19.0.1 
172.20.0.0/16 dev docker_gwbridge proto kernel scope link src 172.20.0.1 linkdown 
172.21.0.0/16 dev br-45650df4d22f proto kernel scope link src 172.21.0.1 
172.22.0.0/16 dev br-5642504db2e1 proto kernel scope link src 172.22.0.1 
172.25.0.0/16 dev br-be43ca06acac proto kernel scope link src 172.25.0.1 
192.168.1.0/24 dev br1 proto kernel scope link src 192.168.1.7 linkdown 
192.168.3.0/24 via 192.168.5.2 dev br0 proto zebra metric 20 
192.168.5.0/24 dev br0 proto kernel scope link src 192.168.5.10 
192.168.20.0/24 dev virbr3 proto kernel scope link src 192.168.20.1 linkdown 
192.168.70.0/24 via 192.168.5.7 dev br0 proto zebra metric 20 
192.168.88.0/24 via 192.168.5.2 dev br0 proto zebra metric 20 
192.168.250.0/24 dev vlan100 proto kernel scope link src 192.168.250.1 linkdown 
"""
class TestBindDataLoader(TestCase):

    def setUp(self):
        self.directory = "/home/lukas/Documents/dev/axa/config_dump_i36ips02/"

    def test_init(self):
        self.loader = BindDataLoader(self.directory)
        logging.debug(self.loader)

    def test_load_hostname_fqdn(self):
        hostname = BindDataLoader.load_hostname(HOSTNAMES_SINGLE_FQDN)
        self.assertEqual("srv001.hostname.com", hostname)

    def test_load_hostname_multi_fqdn(self):
        with self.assertRaises(ValueError):
            hostname = BindDataLoader.load_hostname(HOSTNAMES_MULTI_FQDN)

    def test_load_hostname_no_fqdn(self):
        hostname = BindDataLoader.load_hostname(HOSTNAMES_NO_FQDN)
        self.assertEqual("srv001", hostname)

    def test_ip_route(self):
