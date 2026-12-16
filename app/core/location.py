"""Best-effort device location via Windows Location Services.

No GPS hardware is assumed: Windows resolves a position from Wi-Fi, IP or a
GPS sensor if one exists. Permission is requested through the official
Windows API and the user sees a clear error if the service is disabled.
Position is used locally to compute prayer times; it is never uploaded.
"""
from __future__ import annotations

import logging
import sys

logger = logging.getLogger(__name__)

SERVICE_DISABLED = (
    "خدمة الموقع في ويندوز غير مفعّلة أو لا يوجد جهاز يوفّر الموقع. "
    "يمكنك تفعيلها من الإعدادات ← الخصوصية ← الموقع، أو اختيار مدينتك يدويًا."
)
PERMISSION_DENIED = (
    "تم رفض إذن الوصول إلى الموقع. يمكنك السماح به من إعدادات ويندوز ← الخصوصية ← الموقع، "
    "أو اختيار مدينتك يدويًا."
)
UNAVAILABLE = (
    "تحديد الموقع تلقائيًا غير متاح على هذا الجهاز. اختر مدينتك يدويًا وسيُحفظ الاختيار."
)


class LocationError(RuntimeError):
    pass


def _explain(exc: BaseException) -> str:
    winerror = getattr(exc, "winerror", None)
    text = str(exc)
    if winerror == -2147023838:  # 0x80070490 ERROR_NOT_FOUND
        return SERVICE_DISABLED
    if "denied" in text.lower() or "access is denied" in text.lower():
        return PERMISSION_DENIED
    if winerror in (-2147024891, -2147217405):  # access denied variants
        return PERMISSION_DENIED
    return f"تعذّر تحديد الموقع: {text[:160]}"


def detect_location(timeout: float = 15.0) -> dict:
    """Return {"lat", "lon", "accuracy"} from Windows Location Services."""
    if sys.platform != "win32":
        raise LocationError(UNAVAILABLE)
    try:
        import asyncio

        from winrt.windows.devices import geolocation
    except Exception as exc:  # optional dependency missing
        logger.info("winrt geolocation unavailable: %s", exc)
        raise LocationError(UNAVAILABLE) from exc

    async def _read() -> dict:
        locator = geolocation.Geolocator()
        try:
            locator.desired_accuracy = geolocation.PositionAccuracy.DEFAULT
        except Exception:
            pass
        try:
            status = await geolocation.Geolocator.request_access_async()
        except OSError as exc:
            raise LocationError(_explain(exc)) from exc
        if int(status) == 2:
            raise LocationError(PERMISSION_DENIED)
        if int(status) != 1:
            raise LocationError(SERVICE_DISABLED)
        try:
            pos = await locator.get_geoposition_async()
        except OSError as exc:
            raise LocationError(_explain(exc)) from exc
        coord = pos.coordinate
        lat = float(coord.latitude)
        lon = float(coord.longitude)
        if lat == 0.0 and lon == 0.0:
            raise LocationError(SERVICE_DISABLED)
        return {
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "accuracy": float(getattr(coord, "accuracy", 0) or 0),
        }

    try:
        return asyncio.run(asyncio.wait_for(_read(), timeout=timeout))
    except LocationError:
        raise
    except asyncio.TimeoutError as exc:
        raise LocationError(
            "لم يستجب نظام تحديد الموقع في الوقت المتوقع. حاول مرة أخرى أو اختر مدينتك يدويًا."
        ) from exc
    except Exception as exc:  # pragma: no cover - platform dependent
        logger.exception("Location detection failed")
        raise LocationError(_explain(exc)) from exc
