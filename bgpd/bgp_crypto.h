// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * BGP crypto_routes address family (SAFI_CRYPTO)
 *
 * crypto_routes is a control-plane-only BGP address family that distributes
 * IPv4/IPv6 reachability decorated with cryptographic metadata. It is modelled
 * on the newest existing SAFI (SAFI_UNREACH, bgp_unreach.c/.h) and carried as a
 * new SAFI under the standard AFI_IP / AFI_IP6 (design decision D1).
 */
#ifndef _FRR_BGP_CRYPTO_H
#define _FRR_BGP_CRYPTO_H

#include "bgpd/bgpd.h"
#include "bgpd/bgp_route.h"

/*
 * crypto_routes reuse the standard IP-prefix NLRI encoding (design decision
 * D2): the NLRI key is a plain IPv4/IPv6 prefix and the cryptographic metadata
 * travels in a dedicated BGP path attribute, not in the NLRI. The family is
 * control-plane only and is never installed into the zebra/kernel FIB
 * (design decision D3 - see the SAFI_CRYPTO guard in bgp_zebra_announce()).
 */
extern int bgp_nlri_parse_crypto(struct peer *peer, struct attr *attr,
				 struct bgp_nlri *packet, bool withdraw);

#endif /* _FRR_BGP_CRYPTO_H */
