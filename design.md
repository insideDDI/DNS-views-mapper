# DNS service modelling Classes:


```mermaid
classDiagram
    class DnsServer {
        +list[str] ip_address
        +str name
    }
    class DnsView {
        +list[str]  match_desitinations
        +list[str]  match_clients
        +list[str]  default_forwarders
        +str        custom_root_hints
        +bool       recursion
    }


    class DnsZone {
        +str name
        +str_enum[auth,forward,reverse] zone_type
        +list[DnsServer]  master
        +list[DnsServer]  forwarders
        +list[DnsServer]  delegations
    }

    DnsServer "1" -- "1..*" DnsView
    DnsView "1" -- "1..*" DnsZone
```
