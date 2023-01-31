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

## Server to Zone mapping 

```mermaid
    flowchart LR
    s[server] --> s_ip[IP Addresses list]

    v[DNS view]

    v -- listen --> s_ip

    s --> v

    z[DNS Zones auth] --> zone1[Zone X]
    z --> zone2[Zone Y]
    z --> zone3[Zone Z]
 

    f[DNS Zones forwarding]
    f_ip[Forwarder IP] --> xb[Server y]
    f --> f_ip

    fa[Forward all] 
    fa_ip[Forwarder IP]
    fa --> fa_ip --> xa[Server x]
    v --> z
    v --> f
   
    v --> fa
```
