#!/usr/bin/env python
# SPDX-License-Identifier: ISC

#
# test_bgp_crypto_routes.py
# Part of NetDEF Topology Tests
#

"""
test_bgp_crypto_routes.py: validate the control-plane-only crypto_routes
address family (SAFI_CRYPTO).

Topology (all iBGP, AS 65001):

    +----+   s1   +----+   s2   +----+
    | r1 |--------| r2 |--------| r3 |
    +----+        +----+        +----+
   crypto ON    crypto ON     crypto OFF

- r1 originates crypto_routes (IPv4 + IPv6) via 'network' and advertises them
  to r2 over the crypto address family.
- r2 receives them, best-path selects them, but must NOT install them into the
  FIB (control-plane only, design decision D3).
- r3 does NOT configure the crypto family: its session to r2 must stay
  Established and it must never receive crypto_routes (graceful interop).

Covers test-plan cases F1 (capability negotiation), F2/F3 (IPv4/IPv6 NLRI
exchange), F6 (no-FIB), F7 (graceful interop).
"""

import json
import functools
import os
import sys
import pytest

CWD = os.path.dirname(os.path.realpath(__file__))
sys.path.append(os.path.join(CWD, "../"))

# pylint: disable=C0413
from lib import topotest
from lib.topogen import Topogen, TopoRouter, get_topogen
from lib.topolog import logger

pytestmark = [pytest.mark.bgpd]


def build_topo(tgen):
    for routern in ["r1", "r2", "r3"]:
        tgen.add_router(routern)

    # r1 --- s1 --- r2 --- s2 --- r3
    switch = tgen.add_switch("s1")
    switch.add_link(tgen.gears["r1"])
    switch.add_link(tgen.gears["r2"])

    switch = tgen.add_switch("s2")
    switch.add_link(tgen.gears["r2"])
    switch.add_link(tgen.gears["r3"])


def setup_module(module):
    tgen = Topogen(build_topo, module.__name__)
    tgen.start_topology()

    for rname, router in tgen.routers().items():
        router.load_config(
            TopoRouter.RD_ZEBRA, os.path.join(CWD, "{}/zebra.conf".format(rname))
        )
        router.load_config(
            TopoRouter.RD_BGP, os.path.join(CWD, "{}/bgpd.conf".format(rname))
        )

    tgen.start_router()


def teardown_module(module):
    tgen = get_topogen()
    tgen.stop_topology()


def _check_af_peer_established(router, cmd, peer):
    """Return None once `peer` is Established in the given AF summary."""
    expected = {"peers": {peer: {"state": "Established"}}}
    test_func = functools.partial(
        topotest.router_json_cmp, router, cmd, expected
    )
    _, res = topotest.run_and_expect(test_func, None, count=60, wait=1)
    return res


def test_bgp_convergence():
    "All sessions come up; the crypto AF negotiates on r1<->r2 (F1)."
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r1, r2, r3 = tgen.gears["r1"], tgen.gears["r2"], tgen.gears["r3"]

    # A peer only appears in the crypto AF summary if the crypto MP capability
    # was negotiated - so this doubles as the capability-negotiation check.
    assert (
        _check_af_peer_established(
            r1, "show bgp ipv4 crypto-routes summary json", "10.0.12.2"
        )
        is None
    ), "r1: IPv4 crypto session to r2 did not establish"
    assert (
        _check_af_peer_established(
            r1, "show bgp ipv6 crypto-routes summary json", "2001:db8:12::2"
        )
        is None
    ), "r1: IPv6 crypto session to r2 did not establish"
    assert (
        _check_af_peer_established(
            r2, "show bgp ipv4 crypto-routes summary json", "10.0.12.1"
        )
        is None
    ), "r2: IPv4 crypto session to r1 did not establish"
    # r3 has a plain iBGP session to r2 (no crypto AF).
    assert (
        _check_af_peer_established(
            r3, "show bgp ipv4 unicast summary json", "10.0.23.2"
        )
        is None
    ), "r3: unicast session to r2 did not establish"


def test_crypto_routes_ipv4_exchange():
    "r1's IPv4 crypto_routes reach r2 (F2)."
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r2 = tgen.gears["r2"]
    expected = {"routes": {"10.100.1.0/24": [{}], "10.100.2.0/24": [{}]}}
    test_func = functools.partial(
        topotest.router_json_cmp, r2, "show bgp ipv4 crypto-routes json", expected
    )
    _, res = topotest.run_and_expect(test_func, None, count=60, wait=1)
    assert res is None, "r2 did not receive r1's IPv4 crypto_routes"


def test_crypto_routes_ipv6_exchange():
    "r1's IPv6 crypto_routes reach r2 (F3)."
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r2 = tgen.gears["r2"]
    expected = {"routes": {"2001:db8:100::/64": [{}]}}
    test_func = functools.partial(
        topotest.router_json_cmp, r2, "show bgp ipv6 crypto-routes json", expected
    )
    _, res = topotest.run_and_expect(test_func, None, count=60, wait=1)
    assert res is None, "r2 did not receive r1's IPv6 crypto_routes"


def test_no_fib_install():
    "crypto_routes are never installed into the FIB (F6, design decision D3)."
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r2 = tgen.gears["r2"]
    # The prefix is present in the BGP crypto RIB (asserted above) but must be
    # absent from the zebra IPv4 RIB.
    output = r2.vtysh_cmd("show ip route 10.100.1.0/24 json", isjson=True)
    assert output == {} or "10.100.1.0/24" not in output, (
        "crypto_routes leaked into the FIB on r2: %s" % json.dumps(output)
    )


def test_graceful_interop():
    "r3 (no crypto AF) stays up and never receives crypto_routes (F7)."
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r3 = tgen.gears["r3"]

    # Session to r2 is Established (already checked in convergence, re-assert).
    assert (
        _check_af_peer_established(
            r3, "show bgp ipv4 unicast summary json", "10.0.23.2"
        )
        is None
    ), "r3: session to r2 dropped"

    # r3 must not have learned any crypto_routes.
    output = r3.vtysh_cmd("show bgp ipv4 crypto-routes json", isjson=True)
    routes = output.get("routes", {}) if isinstance(output, dict) else {}
    assert "10.100.1.0/24" not in routes and "10.100.2.0/24" not in routes, (
        "r3 unexpectedly learned crypto_routes: %s" % json.dumps(routes)
    )


def test_memory_leak():
    "Run the memory leak test and report results."
    tgen = get_topogen()
    if not tgen.is_memleak_enabled():
        pytest.skip("Memory leak test/report is disabled")
    tgen.report_memory_leaks()


if __name__ == "__main__":
    args = ["-s"] + sys.argv[1:]
    sys.exit(pytest.main(args))
