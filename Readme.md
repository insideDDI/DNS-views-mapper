# DNS Views mapper

Files pre-provisioning schema
- Bind9 configuration
  - Use the dump script to get all the information from bind server
  - remove tags not supported by the library:
    - rndc-key
    - avoid ports
  - convert bind9 config to JSON 
  - 

```mermaid
    flowchart TD
    sb[Bind DNS server] 
    si[Infoblox NIOS]
    sm[MS DNS server]
    sq[QIP DNS server]
    
    sb --> j1[Bind Config parser]
    sm --> j2[MS Config parser]
    
    sf[Standardized format]
    
    j1 --> sf
    j2 --> sf
    sq -- API --> sf
    si -- API --> sf
    sf --> d
    d[SQLite Database]
    d -- graphing library --> g
    g[DNS Relationships graph]
```

Elements on the diagram:

```mermaid
    flowchart LR
    server[DNS Server]
    view[DNS view]
    master[master DNS zones]
    forward[forwarded DNS zones]
    slave[slave DNS zones]
    forward-all[Default forwarder]
    other-servers[Other DNS servers]
    other-masters[Other DNS servers]
    
    server --- view
    view --- master
    view --- forward
    view --- slave
    view --- forward-all
    forward -- forwarding --> other-servers
    other-masters -- zone transfer --> slave
    
```