# Add infoblox model to dns vievs mapper


structure of infoblox objects: 

- member: server definition
- member_dns: parameters of member DNS views
- view: 
  - name: name of the view
  - comment: comment for the view
  - extattrs: external attributes for the view
- zone_auth: list of authoritative zones
- zone_forward: list of forward zones

mapping to resolution chart: check ../design.md for graph layout

flow: 
- map infoblox objects to resolution chart
- based on Infoblox export data
- output in dotlang and mermaid