from unittest import TestCase

from main import ConfigLoader

class TestLoadConfig(TestCase):
    def test_process(self):
        loader = ConfigLoader(
            '172.20.116.11',
            'carz1001.ppprivmgmt.intraxa',
            '/home/lukas/Documents/dev/axa/Downloads/results/carz1001_dns-named_flat.conf-named.json')
        loader.process()
