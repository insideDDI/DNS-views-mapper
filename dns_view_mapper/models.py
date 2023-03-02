"""Database models."""
from typing import Optional
from enum import Enum as en

from pydantic import BaseModel
from sqlalchemy import (
        create_engine,
        select,
        Column,
        Enum,
        Integer,
        String,
        ForeignKey,
        Table,
        MetaData
        )
from sqlalchemy.orm import (
        relationship,
        backref,
        Session,
        Mapped,
        Query
        )
from sqlalchemy.ext.declarative import declarative_base


engine = create_engine('sqlite:///database.db')
session=Session(engine)

Base = declarative_base()

class IPType(en):
    server = 'server',
    destination = 'destination'
    client = 'client'
    forwarder = 'forwarder'

class DnsServer(Base):
    __tablename__ = 'dns_server'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    name = Column(String)
    ip_addresses = relationship(
            "IPAddress", back_populates="server", cascade="all, delete-orphan")

    dns_views: Optional["DnsView"] = relationship('DnsView')

    # dns_zones: Optional["Zone"] = relationship("Zone")
    
    def __repr__(self):
        addresses = ",".join([ipa.address for ipa in self.ip_addresses])
        return f'DnsServer name={self.name}, addresses=[{addresses}]'

class IPAddress(Base):
    __tablename__ = 'ip_address'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    address = Column(String)
    server_id = Column(Integer,ForeignKey('dns_server.id'), nullable=False)
    server = relationship("DnsServer", back_populates='ip_addresses')

    def __repr__(self):
        return f'IPAddress={self.address}'

class ViewIPAddress(Base):
    __tablename__ = 'view_ip_address'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    address = Column(String)
    address_type = Column(Enum(IPType))
    view_id = Column(Integer,ForeignKey('dns_view.id'), nullable=False)
    view = relationship("DnsView")

    def __repr__(self):
        return f'IPAddress={self.address}'


class ViewNetwork(Base):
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
        return f'IPAddress={self.address}'

class DnsView(Base):
    __tablename__ = 'dns_view'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    name = Column(String)
    # server = relationship('DnsServer')
    server_id = Column(Integer, ForeignKey('dns_server.id'))
    zones = relationship("Zone", back_populates="dns_view")

    def __repr__(self):
        return f'DnsView: name={self.name}, server_id={self.server_id}'

class ZoneType(en):
    master = 'master'
    slave = 'slave'
    forward = 'forward'
    hint = 'hint'

class ZoneIPAddress(Base):
    __tablename__ = 'zone_ip_address'
    id = Column(Integer, primary_key=True)
    address = Column(String)
    zone_id = Column(Integer,ForeignKey('zone.id'), nullable=False)
    type = Column(Enum(IPType))

    def __repr__(self):
        return f'IPAddress={self.address}'


class Zone(Base):
    __tablename__ = 'zone'
    __allow_unmapped__ = True

    id = Column(Integer, primary_key=True)
    dns_view_id = Column(Integer, ForeignKey('dns_view.id'))
    dns_view = relationship('DnsView', back_populates='zones')
    zone_type = Column(Enum(ZoneType))
    
    forwarders = relationship('ZoneIPAddress')
    # masters = Column(Integer, ForeignKey('ip_address.id'))
    name = Column(String)

    def __repr__(self) -> str:
        return f'Zone {self.zone_type.value} {self.name}'

Base.metadata.create_all(engine)
