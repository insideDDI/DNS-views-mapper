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
