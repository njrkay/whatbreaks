# WhatBreaks rules: network and public exposure (WB-N)

Part of the rule book; read `rules` (in this folder) first for the ground rules (sections 0.1 to 0.6) and the verdict.

## 5. Exposure rules (WB-N)

All kinds except delete, read, no-op, forget. For create, before is empty.

### 5.1 Is a source the internet?

A string source is **open** when (case-insensitive) it is exactly the all-IPv4 range (all-zero address, prefix /0), the all-IPv6 range (prefix /0), an asterisk,
`internet` or `any` (Azure `Internet`, `Any`, `*`); or it parses as an IPv4/IPv6 network (host bits
ignored, so an address with a /8 suffix means its whole first-octet /8; a bare address is a single
host), is **not** entirely inside one non-internet block, and is /8 or wider (IPv6 /16 or wider).

Non-internet blocks (by name; you know their exact ranges):

| Block | IPv4 or IPv6 |
|---|---|
| "this network" (first octet 0, a /8) | IPv4 |
| the three RFC 1918 private ranges | IPv4 |
| RFC 6598 shared address space (carrier-grade NAT, a /10) | IPv4 |
| loopback (a /8) | IPv4 |
| RFC 3927 link-local (a /16) | IPv4 |
| multicast (a /4) | IPv4 |
| reserved for future use (a /4) | IPv4 |
| loopback (one single address) | IPv6 |
| unique local addresses (fc00 prefix, /7) | IPv6 |
| link-local (fe80 prefix, /10) | IPv6 |
| multicast (ff00 prefix, /8) | IPv6 |

Open: the whole IPv4 space split into /1 halves or /2 quarters; any public /8 (first octet 1, say);
the /8 with first octet 100, because it is wider than the shared-address /10 inside it; a /7 that
contains the first RFC 1918 range, because it is wider than that range; the IPv6 global unicast /3;
any IPv6 /16 outside the blocks above.
Not open: the RFC 1918 ranges themselves, the "this network" /8, the unique-local /7, the IPv6
documentation /32, a single public host address, a public /24 (narrower than /8), tags like
`VirtualNetwork`, security group IDs, null, non-strings.

**Start/end ranges** (WB-N006): split the range into the fewest aligned CIDR blocks; open if any
block is open. In practice: open when the range covers a whole aligned public /8 (every address with
that first octet) or summarises to a block wider than /8: a start at the all-zero address with
an end at the top of the lower half of the space is the lower /1. Unparseable addresses are not
open.

### 5.2 Rating an opened port range (first match)

1. Protocol `icmp`, `icmpv6`, `1` or `58`: LOW (ICMP only).
2. All traffic, or 0 to 65535: CRITICAL.
3. A port from `resource-catalog.md` § Ports treated as admin/database ports lies inside the range:
   CRITICAL (so 0-1024 or 20-23 are CRITICAL).
4. Range under 2000 ports, all of them 80 or 443: LOW (normal for an internet-facing endpoint).
5. Range under 2000 ports, all in 80, 443, 3000, 8000, 8080, 8443, 8888: HIGH (alternate web).
6. Range of 100 ports or more: HIGH (wide range).
7. Any other port or range, TCP or UDP: HIGH.

### 5.3 Reading ports

- AWS (`protocol` or `ip_protocol`, `from_port`, `to_port`): all traffic when protocol is `-1`,
  `all`, `*` or `any`; a port is not a number; tcp/udp/`6`/`17` with 0 to 0; or 0 to 65535. Missing
  from = 0, missing to = from, missing protocol = tcp. `-1` all, `6` tcp, `17` udp, `1` icmp, `58`
  icmpv6.
- GCP `allow[]`: `ports` entries `22`, `80-90`; no ports, `*`, `all`, `any` = all; protocol `all`
  or `-1` = all; `icmp` = ICMP. `deny` blocks are ignored.
- Azure `destination_port_range` + `destination_port_ranges`: same parsing; none given = all; all
  traffic only when the range is 0 to 65535 (protocol `*` with one port is just that port).

### WB-N001: Inbound RANGE open to the internet

| Type | Rules read |
|---|---|
| `aws_security_group`, `aws_default_security_group` | each `ingress[]`; sources `cidr_blocks` + `ipv6_cidr_blocks` |
| `aws_security_group_rule` | when `type` is `ingress` (missing counts as ingress); same source fields |
| `aws_vpc_security_group_ingress_rule` | `cidr_ipv4`, `cidr_ipv6`, `ip_protocol`, ports |
| `google_compute_firewall` | `direction` INGRESS (default), not `disabled` = true; `source_ranges`; `allow[]` |
| `azurerm_network_security_rule` | `direction` Inbound and `access` Allow (both default); `source_address_prefix` + `source_address_prefixes` |
| `azurerm_network_security_group` | each `security_rule[]` read as above |

An open rule = (port low, port high, all-traffic, sorted open sources, protocol); non-open sources are
ignored. Fires once per open rule present after and absent before (create: all). An untouched open
rule does not fire again; changing its ports or protocol, or adding another open source, does.
Egress never fires. Severity: 5.2. What: "allows inbound RANGE from SOURCES, REASON" (sources withheld
if sensitive). Fix: restrict the source to known CIDRs, a VPN/bastion, or a security group; for admin
ports use SSM Session Manager / IAP / Bastion instead of a public listener.

### WB-N002: External exposure

- LOW "External IP on a VM": `google_compute_instance`, after has a `network_interface[]` with
  non-empty `access_config`, and kind create or before had none. Fix: prefer private VMs with Cloud
  NAT and IAP TCP forwarding.
- HIGH "Search domain without VPC options (internet endpoint)": `aws_opensearch_domain` /
  `aws_elasticsearch_domain`, kind **create** only, `vpc_options` empty or absent, not unknown. Fix:
  deploy inside a VPC and use fine-grained access control.

### WB-N003: Public toggles

**EKS:** `aws_eks_cluster`, `vpc_config[0]`. Fires when after `endpoint_public_access` is true and
(before was not true, or after `public_access_cidrs` has an open source while before had none).
HIGH if after has an open CIDR or `public_access_cidrs` is empty/absent; MEDIUM if restricted to
non-open CIDRs. Title "EKS API endpoint reachable from the internet". Fix: restrict
`public_access_cidrs` to known ranges, or use a private endpoint only.

**Toggle table:** fires when the after value is unsafe and (kind create, or before was not unsafe);
skipped if unknown; null after never fires. What: "`attr` is A (was B)".

| Types | Attribute = unsafe | Sev | Title | Fix |
|---|---|---|---|---|
| `aws_db_instance`, `aws_rds_cluster_instance`, `aws_redshift_cluster`, `aws_docdb_cluster_instance`, `aws_neptune_cluster_instance`, `aws_rds_cluster` | `publicly_accessible` = true | CRITICAL | Database reachable from the internet | Set it false; reach the database via the VPC, a bastion, or SSM port forwarding |
| `aws_instance`, `aws_launch_template`, `aws_launch_configuration` | top-level `associate_public_ip_address` = true | LOW | Public IP on an instance | Private subnets with NAT; SSM/IAP for access |
| `aws_lambda_function_url` | `authorization_type` = `NONE` | HIGH | Lambda function URL callable without authentication | `AWS_IAM`, or API Gateway with auth |
| `aws_s3_bucket_acl`, `aws_s3_bucket` | `acl` = `public-read`, `public-read-write` or `authenticated-read` | CRITICAL | Public bucket ACL | `private` plus bucket policy/IAM; account-level public access block |
| `aws_lb`, `aws_alb`, `aws_elb` | `internal` = false | MEDIUM | Internet-facing load balancer | If it must be public, TLS listeners and a WAF |
| `azurerm_storage_account` | `allow_nested_items_to_be_public` = true | HIGH | Storage account allows public blobs | Set false unless the container serves public content |
| `azurerm_storage_account` | `allow_blob_public_access` = true | HIGH | Storage account allows public blobs | Set false unless the container serves public content |
| `azurerm_storage_account`, `azurerm_mssql_server`, `azurerm_postgresql_flexible_server`, `azurerm_key_vault`, `azurerm_container_registry`, `azurerm_cosmosdb_account` | `public_network_access_enabled` = true | MEDIUM | Public network access enabled | Private endpoints; disable public network access |
| `google_storage_bucket` | `public_access_prevention` = `inherited` | MEDIUM | Public access prevention not enforced | Set it to `enforced` |
| `azurerm_kubernetes_cluster` | `private_cluster_enabled` = false | LOW | AKS API endpoint public | Private cluster or authorized IP ranges |

### WB-N004 / WB-N005: Cloud SQL

`google_sql_database_instance`. Open networks = when `settings[0].ip_configuration[0].ipv4_enabled`
is truthy, each `authorized_networks[].value` that is open (5.1).

- WB-N004 CRITICAL "Cloud SQL instance reachable from the whole internet": after open networks minus
  before open networks is non-empty. Fix: remove the all-IPv4 (/0) authorized network; use private IP,
  the Cloud SQL Auth Proxy, or specific CIDRs.
- WB-N005 LOW "Cloud SQL public IP enabled": only if N004 did not fire; `ipv4_enabled` truthy after
  and not before (create counts as not before). Fix: prefer private IP unless external access is
  required.

### WB-N006: Database firewall opened to the internet

- Types: `azurerm_postgresql_flexible_server_firewall_rule`,
  `azurerm_mysql_flexible_server_firewall_rule`, `azurerm_mssql_firewall_rule`,
  `azurerm_postgresql_firewall_rule`, `azurerm_mysql_firewall_rule`, `azurerm_mariadb_firewall_rule`,
  `azurerm_sql_firewall_rule`, `azurerm_redis_firewall_rule`.
- Start = `start_ip_address` or `start_ip`; end = `end_ip_address` or `end_ip`.
- Fires when (start and end are both the all-zero address, or the range is open per 5.1) and (kind create, or
  the start/end pair changed).
- HIGH for start and end both the all-zero address (Azure-services-only: any Azure tenant's resources can connect).
  CRITICAL for an open range (all-zero to all-ones address: the entire IPv4 internet; otherwise a
  wide public slice of the internet).
- Not: narrow or private ranges; an unchanged rule on update.
- Fix: restrict to specific client ranges or use private endpoints / VNet rules.

### WB-N007: Repository becomes public

`github_repository`: after `visibility` = `public` and (create or before not `public`), or after
`private` = false and (create or before not false); skipped if `visibility` is unknown. HIGH. Fix:
confirm no secrets or private history are in the repository before making it public.

---
