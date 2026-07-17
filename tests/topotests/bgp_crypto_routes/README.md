# bgp_crypto_routes topotest

Integration test for the control-plane-only `crypto_routes` address family
(SAFI_CRYPTO).

## Topology

```
    +----+   s1   +----+   s2   +----+
    | r1 |--------| r2 |--------| r3 |
    +----+        +----+        +----+
   crypto ON    crypto ON     crypto OFF
   originates   receives      no crypto AF
```

All routers are iBGP in AS 65001.

- **r1** originates IPv4 (`10.100.1.0/24`, `10.100.2.0/24`) and IPv6
  (`2001:db8:100::/64`) crypto_routes via `network`, over the crypto address
  family to r2.
- **r2** receives and best-path selects them, and must **not** install them in
  the FIB.
- **r3** does not configure the crypto family; its session to r2 must stay up
  and it must never receive crypto_routes.

## Test cases (map to `docs/crypto_routes/09-validation-test-plan.md`)

| Test | Plan | Checks |
|------|------|--------|
| `test_bgp_convergence` | F1 | crypto MP capability negotiates on r1<->r2 (peer appears Established in the crypto AF summary); r2<->r3 unicast up |
| `test_crypto_routes_ipv4_exchange` | F2 | r2 learns r1's IPv4 crypto_routes |
| `test_crypto_routes_ipv6_exchange` | F3 | r2 learns r1's IPv6 crypto_routes |
| `test_no_fib_install` | F6 | the crypto prefix is absent from r2's zebra IPv4 RIB |
| `test_graceful_interop` | F7 | r3 session stays Established and r3 never learns crypto_routes |

## Run

```
sudo pytest -s tests/topotests/bgp_crypto_routes/
```

Requires a built FRR (`bgpd` + `zebra`) with `crypto_routes` support and the
topotest framework (see `doc/developer/topotests.rst`).
