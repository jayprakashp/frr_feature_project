// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * BGP crypto_routes address family (SAFI_CRYPTO)
 *
 * Control-plane-only SAFI carried under AFI_IP / AFI_IP6. See bgp_crypto.h for
 * the design rationale and bgp_unreach.c for the reference "newest SAFI"
 * template this module is modelled on.
 */
#include <zebra.h>

#include "prefix.h"
#include "log.h"
#include "stream.h"

#include "bgpd/bgpd.h"
#include "bgpd/bgp_route.h"
#include "bgpd/bgp_packet.h"
#include "bgpd/bgp_crypto.h"

/*
 * Decode crypto_routes NLRI.
 *
 * crypto_routes carry ordinary IPv4/IPv6 prefixes (design decision D2); the
 * cryptographic metadata travels in a separate BGP path attribute. We
 * therefore delegate to the shared IP-prefix decoder bgp_nlri_parse_ip(),
 * which already performs every prefix-length and packet-overflow check and
 * inherits AddPath handling. bgp_nlri_parse_ip() treats a NULL attr as a
 * withdraw, matching the mp_withdraw convention of the other SAFI parsers, so
 * the resulting routes are stored in / removed from rib[afi][SAFI_CRYPTO],
 * best-path selected, and (per design decision D3) never handed to zebra.
 *
 * A dedicated parser is kept - rather than routing SAFI_CRYPTO straight to
 * bgp_nlri_parse_ip() in bgp_nlri_parse() - so this module owns a stable seam
 * for the crypto-specific NLRI/attribute validation that will grow here.
 */
int bgp_nlri_parse_crypto(struct peer *peer, struct attr *attr,
			  struct bgp_nlri *packet, bool withdraw)
{
	return bgp_nlri_parse_ip(peer, withdraw ? NULL : attr, packet);
}
