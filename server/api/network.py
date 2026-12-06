"""
Network API routes for Lavender.
Provides network overview, interface inspection, WiFi scanning, ping, and DNS resolution.
"""
import asyncio
import re

from fastapi import APIRouter, Depends, HTTPException, Query

from server.auth.deps import require_session
from server.auth.session import UserSession
from server.services.network import (
    dns_lookup,
    get_dns_info,
    get_gateways,
    get_ip_addresses,
    get_network_summary,
    get_wifi_info,
    ping_test,
    scan_wifi_networks,
)

router = APIRouter()

_INVALID_TARGET_MSG = "Invalid target format"
_INVALID_DOMAIN_MSG = "Invalid domain format"


@router.get("", summary="Get complete network information")
@router.get("/", include_in_schema=False)
@router.get("/network", include_in_schema=False)
async def api_network(session: UserSession = Depends(require_session)):
    """Get complete network summary, interface IPs, WiFi link details, and routes."""
    dns_info, summary, interfaces, wifi, gateways = await asyncio.gather(
        asyncio.to_thread(get_dns_info),
        asyncio.to_thread(get_network_summary),
        asyncio.to_thread(get_ip_addresses),
        asyncio.to_thread(get_wifi_info),
        asyncio.to_thread(get_gateways),
    )
    return {
        "summary": summary,
        "interfaces": interfaces,
        "wifi": wifi,
        "dns": dns_info.get("upstream_ips", []),
        "dns_details": dns_info,
        "gateways": gateways,
    }


@router.get(
    "/ping",
    summary="Ping a target IP or host",
    responses={400: {"description": _INVALID_TARGET_MSG}},
)
@router.get(
    "/network/ping",
    include_in_schema=False,
    responses={400: {"description": _INVALID_TARGET_MSG}},
)
async def api_ping(
    target: str = Query("8.8.8.8", description="Target IP or hostname to ping"),
    count: int = Query(3, ge=1, le=10, description="Ping packet count"),
    session: UserSession = Depends(require_session),
):
    """Ping a remote address and return round-trip latency and loss statistics."""
    target_clean = target.strip()
    if not re.match(r"^[a-zA-Z0-9.:_-]+$", target_clean) or target_clean.startswith("-"):
        raise HTTPException(status_code=400, detail=_INVALID_TARGET_MSG)
    return await asyncio.to_thread(ping_test, target_clean, count=count)


@router.get(
    "/dns-query",
    summary="DNS resolution test",
    responses={400: {"description": _INVALID_DOMAIN_MSG}},
)
@router.get(
    "/network/dns-query",
    include_in_schema=False,
    responses={400: {"description": _INVALID_DOMAIN_MSG}},
)
async def api_dns_query(
    domain: str = Query("google.com", description="Domain to resolve"),
    session: UserSession = Depends(require_session),
):
    """Test resolving a domain and measure lookup latency."""
    domain_clean = domain.strip().lower()
    if not re.match(r"^[a-zA-Z0-9.:_-]+$", domain_clean) or domain_clean.startswith("-"):
        raise HTTPException(status_code=400, detail=_INVALID_DOMAIN_MSG)
    return await asyncio.to_thread(dns_lookup, domain_clean)


@router.post("/wifi-scan", summary="Scan nearby WiFi SSIDs")
@router.post("/network/wifi-scan", include_in_schema=False)
async def api_wifi_scan(
    session: UserSession = Depends(require_session),
):
    """Trigger WiFi scan for nearby broadcast networks."""
    networks = await asyncio.to_thread(scan_wifi_networks)
    return {"networks": networks}
