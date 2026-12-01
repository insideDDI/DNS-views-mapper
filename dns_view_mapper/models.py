"""Database models."""
from enum import Enum as en
from typing import Optional

from sqlalchemy import (
    create_engine,
    Column,
    Enum,
    Integer,
    String,
    ForeignKey,
    Boolean,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import (
    relationship,
    Session
)

engine = create_engine('sqlite:///database.db')
session=Session(engine)

Base = declarative_base()

class IPType(en):
    """DNS View IP Address types mapping."""

    server = 'server',
    destination = 'destination'
    client = 'client'
    forwarder = 'forwarder'
    master = 'master'

class DnsServer(Base):
    """DNS Server database representaition."""

    __tablename__ = 'dns_server'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    name = Column(String)
    ip_addresses = relationship(
            "IPAddress", back_populates="server", cascade="all, delete-orphan")
    dns_views: Optional["DnsView"] = relationship('DnsView')
    
    def __repr__(self):
        """Represent."""
        addresses = ",".join([ipa.address for ipa in self.ip_addresses])
        return f'DnsServer name={self.name}, addresses=[{addresses}]'

class IPAddress(Base):
    """DNS Server IP Address mapping."""

    __tablename__ = 'ip_address'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    address = Column(String)
    address_int = Column(Integer)
    server_id = Column(Integer,ForeignKey('dns_server.id'), nullable=False)
    server = relationship("DnsServer", back_populates='ip_addresses')

    def __repr__(self):
        """Represent."""
        return f'IPAddress={self.address}'

class ViewIPAddress(Base):
    """DNS View IP Address mapping."""

    __tablename__ = 'view_ip_address'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    address = Column(String)
    address_type = Column(Enum(IPType))
    view_id = Column(Integer,ForeignKey('dns_view.id'), nullable=False)
    view = relationship("DnsView")

    def __repr__(self):
        """Represent."""
        return f'IPAddress={self.address}'


class ViewNetwork(Base):
    """DNS View IP Network mapping."""

    __tablename__ = 'view_ip_network'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    address = Column(String)
    address_type = Column(Enum(IPType))
    view_id = Column(Integer,ForeignKey('dns_view.id'), nullable=False)
    view = relationship("DnsView")
    network_start = Column(Integer)
    network_end = Column(Integer)

    def __repr__(self):
        """Represent."""
        return f'IPAddress={self.address}'

class DnsView(Base):
    """DNS View database representation."""

    __tablename__ = 'dns_view'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    name = Column(String)
    # server = relationship('DnsServer')
    server_id = Column(Integer, ForeignKey('dns_server.id'))
    # True when this view forwards all queries. Set from the member when
    # the member overrides forwarders and does not let the view replace them.
    forward_only = Column(Boolean, nullable=True)
    # Set only when the view overrides root name servers. INTERNET, or
    # "name address" pairs joined by ", ". Null when the view does not set it.
    root_name_servers = Column(String, nullable=True)
    zones = relationship("Zone", back_populates="dns_view")

    def __repr__(self):
        """Represent."""
        return f'DnsView: name={self.name}, server_id={self.server_id}'

class ZoneType(en):
    """DNS Zone types."""

    master = 'master'
    slave = 'slave'
    forward = 'forward'
    hint = 'hint'

class ZoneIPAddress(Base):
    """DNS Zone server IP Addresses mapping."""

    __tablename__ = 'zone_ip_address'
    id = Column(Integer, primary_key=True)
    address = Column(String)
    zone_id = Column(Integer,ForeignKey('zone.id'), nullable=False)
    type = Column(Enum(IPType))

    def __repr__(self):
        """Represent."""
        return f'IPAddress={self.address}'


class Zone(Base):
    """DNS Zone database representation."""

    __tablename__ = 'zone'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    dns_view_id = Column(Integer, ForeignKey('dns_view.id'))
    dns_view = relationship('DnsView', back_populates='zones')
    zone_type = Column(Enum(ZoneType))
    
    forwarders = relationship('ZoneIPAddress')
    # masters = Column(Integer, ForeignKey('ip_address.id'))
    name = Column(String)
    # FORWARD, IPV4, or IPV6. Null on BIND and Windows rows. IPV4 and IPV6
    # are reverse authoritative zones.
    zone_format = Column(String, nullable=True)

    def __repr__(self) -> str:
        """Represent."""
        return f'Zone {self.zone_type.value} {self.name}'

Base.metadata.create_all(engine)
