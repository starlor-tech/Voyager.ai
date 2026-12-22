import asyncio
import json
import os
import re
import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from io import BytesIO
from typing import Callable, Optional, Dict, Any
from urllib.parse import urlparse

import aiosqlite
import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from auth import get_current_user

_monitor_task: Optional[asyncio.Task] = None

ALLOWED_AFFILIATE_HOSTS = (
    "booking.com",
    "agoda.com",
    "trip.com",
    "expedia.com",
    "expedia.co.in",
    "viator.com",
    "klook.com",
    "yesim.app",
    "kkday.com",
    "aviasales.com",
    "kiwitaxi.com",
    "localrent.com",
    "welcomepickups.com",
    "tiqets.com",
    "google.com",

)


# --------------------------------------------------
# ASYNC EMAIL HELPER (HTTPS RESEND API + SMTP FALLBACK)
# --------------------------------------------------

def _send_email_sync(to_email: str, subject: str, body_text: str, html_body: Optional[str] = None):
    # 1. Preferred on Render Free Tier: HTTPS API via Resend (port 443 is never blocked)
    resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
    resend_from = os.getenv("RESEND_FROM", "VoyagerAI <onboarding@resend.dev>").strip()

    if resend_api_key:
        payload: Dict[str, Any] = {
            "from": resend_from,
            "to": [to_email],
            "subject": subject,
            "text": body_text,
        }
        if html_body:
            payload["html"] = html_body

        resp = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {resend_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
        if not resp.ok:
            raise RuntimeError(f"Resend API error ({resp.status_code}): {resp.text}")
        return

    # 2. Fallback: Standard SMTP (works locally or on paid Render plans with open SMTP ports)
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT") or "587")
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    from_email = os.getenv("SMTP_FROM", smtp_user or "noreply@voyagerai.local").strip()

    if not smtp_host or not smtp_user or not smtp_pass:
        raise RuntimeError(
            "Email service is not configured. Set RESEND_API_KEY (recommended for Render) or SMTP_HOST/SMTP_USER/SMTP_PASS."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"VoyagerAI Travel Concierge <{from_email}>"
    msg["To"] = to_email
    msg.attach(MIMEText(body_text, "plain", "utf-8"))
    if html_body:
        msg.attach(MIMEText(html_body, "html", "utf-8"))

    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
            server.login(smtp_user, smtp_pass)
            server.sendmail(from_email, [to_email], msg.as_string())
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(from_email, [to_email], msg.as_string())


async def send_email_async(
    to_email: str,
    subject: str,
    body_text: str,
    html_body: Optional[str] = None,
):
    await asyncio.to_thread(_send_email_sync, to_email, subject, body_text, html_body)


# --------------------------------------------------
# TRAVELPAYOUTS AFFILIATE LINK RESOLVER
# --------------------------------------------------

def _inject_affiliate_params_sync(raw_url: str, sub_id: str = "voyagerai") -> tuple[str, str]:
    """
    Converts supported travel brand URLs into tracked Travelpayouts partner links
    via the Partner Links API. Falls back cleanly to raw_url if pending approval.
    """
    parsed = urlparse(raw_url)
    host = parsed.netloc.lower()

    partner = "other"
    brand_map = {
        "booking.com": "booking",
        "agoda.com": "agoda",
        "trip.com": "trip",
        "expedia": "expedia",
        "viator.com": "viator",
        "klook.com": "klook",
        "yesim.app": "yesim",
        "kiwitaxi.com": "kiwitaxi",
        "localrent.com": "localrent",
        "welcomepickups.com": "welcomepickups",
        "kkday.com": "kkday",
        "aviasales.com": "aviasales",
        "tiqets.com": "tiqets",
    }
    for domain_key, label in brand_map.items():
        if domain_key in host:
            partner = label
            break
    if partner == "other" and "google.com" in host:
        partner = "google_hotels"

    tp_token = os.getenv("TRAVELPAYOUTS_TOKEN", "").strip()
    tp_marker = os.getenv("TRAVELPAYOUTS_MARKER", "").strip()
    tp_trs = os.getenv("TRAVELPAYOUTS_TRS", "").strip()

    clean_sub_id = re.sub(r"[^A-Za-z0-9_]", "_", sub_id or "voyagerai")[:64]

    if tp_token and tp_marker and tp_trs and partner not in ("other", "google_hotels"):
        try:
            resp = requests.post(
                "https://api.travelpayouts.com/links/v1/create",
                headers={
                    "X-Access-Token": tp_token,
                    "Content-Type": "application/json",
                },
                json={
                    "trs": int(tp_trs),
                    "marker": int(tp_marker),
                    "shorten": False,
                    "links": [{"url": raw_url, "sub_id": clean_sub_id}],
                },
                timeout=4,
            )
            if resp.ok:
                links = resp.json().get("result", {}).get("links", [])
                if links and links[0].get("code") == "success" and links[0].get("partner_url"):
                    return links[0]["partner_url"], partner
        except Exception as err:
            print(f"[AffiliateRedirect] Travelpayouts API fallback ({partner}): {err}")

    return raw_url, partner


async def resolve_affiliate_url_async(raw_url: str, sub_id: str = "voyagerai") -> tuple[str, str]:
    return await asyncio.to_thread(_inject_affiliate_params_sync, raw_url, sub_id)


# --------------------------------------------------
# DATABASE TABLES & MIGRATIONS
# --------------------------------------------------

async def init_service_tables(db_conn: aiosqlite.Connection):
    await db_conn.execute("""
        CREATE TABLE IF NOT EXISTS price_watches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            email TEXT NOT NULL,
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            depart_date TEXT NOT NULL,
            return_date TEXT,
            booked_flight_price REAL NOT NULL,
            hotel_budget REAL,
            preferences TEXT,
            last_checked_at REAL,
            last_notified_at REAL,
            is_active INTEGER DEFAULT 1,
            created_at REAL NOT NULL
        )
    """)
    await db_conn.execute("""
        CREATE TABLE IF NOT EXISTS affiliate_clicks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            partner TEXT NOT NULL,
            destination_url TEXT NOT NULL,
            partner_url TEXT NOT NULL,
            source_feature TEXT DEFAULT 'web_search',
            created_at REAL NOT NULL
        )
    """)
    await db_conn.commit()


async def upgrade_service_schema(db_conn: aiosqlite.Connection):
    for col_def in [
        "hotel_budget REAL",
        "preferences TEXT",
        "last_notified_at REAL",
        "is_active INTEGER DEFAULT 1",
        "created_at REAL",
    ]:
        try:
            await db_conn.execute(f"ALTER TABLE price_watches ADD COLUMN {col_def}")
        except Exception:
            pass
    await db_conn.commit()


# --------------------------------------------------
# LIVE FARE & HOTEL DEAL CHECKER FOR WATCHES
# --------------------------------------------------

def _extract_lowest_price(raw_output: Any) -> Optional[float]:
    if raw_output is None:
        return None
    text = raw_output if isinstance(raw_output, str) else json.dumps(raw_output)

    try:
        parsed = json.loads(text)
        candidates = []

        def _walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in ("price", "total_price", "lowest_price", "price_per_night", "fare", "amount") and isinstance(v, (int, float)):
                        if v > 0:
                            candidates.append(float(v))
                    else:
                        _walk(v)
            elif isinstance(node, list):
                for item in node:
                    _walk(item)

        _walk(parsed)
        if candidates:
            return min(candidates)
    except Exception:
        pass

    matches = re.findall(r"(?:INR|₹|Rs\.?)\s*([0-9,]+(?:\.[0-9]+)?)", text, flags=re.IGNORECASE)
    nums = [float(m.replace(",", "")) for m in matches if float(m.replace(",", "")) > 100]
    return min(nums) if nums else None


async def _evaluate_single_watch(db_conn: aiosqlite.Connection, watch: tuple):
    (
        watch_id,
        user_id,
        email,
        origin,
        destination,
        depart_date,
        return_date,
        target_budget,
        hotel_budget,
        preferences,
    ) = watch

    from flighttools import get_smart_flight_tool
    from hoteltools import get_hotel_tool

    flight_tool = get_smart_flight_tool()
    hotel_tool = get_hotel_tool()

    flight_summary = ""
    hotel_summary = ""
    alerts_triggered = []

    try:
        flight_args: Dict[str, Any] = {
            "origin": origin,
            "destination": destination,
            "departure_date": depart_date,
        }
        if return_date:
            flight_args["return_date"] = return_date

        flight_res = await flight_tool.ainvoke(flight_args)
        lowest_flight = _extract_lowest_price(flight_res)
        if lowest_flight is not None:
            flight_summary = f"Lowest live flight fare ({origin} -> {destination} on {depart_date}): INR {lowest_flight:,.0f}"
            if lowest_flight < float(target_budget):
                savings = float(target_budget) - lowest_flight
                alerts_triggered.append(
                    f"Flight Price Drop: INR {lowest_flight:,.0f} (saves INR {savings:,.0f} vs your INR {target_budget:,.0f} target)"
                )
    except Exception as err:
        print(f"[PriceMonitor] Flight check error for watch #{watch_id}: {err}")

    try:
        effective_hotel_cap = float(hotel_budget) if hotel_budget else round(float(target_budget) * 0.45, 2)
        checkout = return_date or depart_date
        if checkout > depart_date:
            hotel_res = await hotel_tool.ainvoke({
                "location": destination,
                "checkin_date": depart_date,
                "checkout_date": checkout,
                "adults": 1,
            })
            lowest_hotel = _extract_lowest_price(hotel_res)
            if lowest_hotel is not None and lowest_hotel <= effective_hotel_cap:
                hotel_summary = (
                    f"Matching Hotel Deal in {destination} ({depart_date} to {checkout}): "
                    f"starting at INR {lowest_hotel:,.0f} (within your INR {effective_hotel_cap:,.0f} stay budget)"
                )
                alerts_triggered.append(hotel_summary)
    except Exception as err:
        print(f"[PriceMonitor] Hotel check error for watch #{watch_id}: {err}")

    now = time.time()
    await db_conn.execute(
        "UPDATE price_watches SET last_checked_at = ? WHERE id = ?",
        (now, watch_id),
    )

    if alerts_triggered and email:
        pref_line = f"\nSaved Trip Preferences: {preferences}" if preferences else ""
        subject = f"VoyagerAI Deal Alert: {origin} to {destination} ({depart_date})"
        body_text = (
            f"Hi {user_id},\n\n"
            f"Good news! Our background deal monitor found new savings matching your trip watch:\n\n"
            + "\n".join(f"• {item}" for item in alerts_triggered)
            + f"\n\n{flight_summary}\n{hotel_summary}{pref_line}\n\n"
            f"Log in to VoyagerAI to compare platforms and lock in your booking.\n"
            f"— VoyagerAI Travel Concierge"
        )
        try:
            await send_email_async(to_email=email, subject=subject, body_text=body_text)
            await db_conn.execute(
                "UPDATE price_watches SET last_notified_at = ? WHERE id = ?",
                (now, watch_id),
            )
        except Exception as err:
            print(f"[PriceMonitor] Email send error for watch #{watch_id}: {err}")

    await db_conn.commit()


async def _price_monitor_loop(get_db_conn: Callable[[], Optional[aiosqlite.Connection]]):
    interval_hours = float(os.getenv("PRICE_CHECK_INTERVAL_HOURS") or "4")
    interval_seconds = max(300.0, interval_hours * 3600.0)

    while True:
        try:
            await asyncio.sleep(interval_seconds)
            db = get_db_conn()
            if db is None:
                continue

            async with db.execute(
                """
                SELECT rowid, user_id, email, origin, destination, depart_date, return_date,
                       booked_flight_price, hotel_budget, preferences
                FROM price_watches
                WHERE COALESCE(is_active, 1) = 1
                """
            ) as cursor:
                watches = await cursor.fetchall()

            for watch in watches:
                await _evaluate_single_watch(db, watch)
        except asyncio.CancelledError:
            break
        except Exception as err:
            print(f"[PriceMonitor] Loop error: {err}")


def start_price_monitor(get_db_conn: Callable[[], Optional[aiosqlite.Connection]]):
    global _monitor_task
    if _monitor_task is None or _monitor_task.done():
        _monitor_task = asyncio.create_task(_price_monitor_loop(get_db_conn))


def stop_price_monitor():
    global _monitor_task
    if _monitor_task and not _monitor_task.done():
        _monitor_task.cancel()
        _monitor_task = None


# --------------------------------------------------
# PDF GENERATOR HELPER (UNICODE-SAFE FOR HELVETICA)
# --------------------------------------------------

def _normalize_pdf_text(text: str) -> str:
    """Convert common Unicode symbols into clean Latin-1 equivalents so PDF fonts never garble or crash."""
    replacements = {
        "₹": "INR ",
        "→": "->",
        "⇄": "<->",
        "↗": "",
        "•": "-",
        "—": "--",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    # Convert markdown links [Label](URL) -> Label: URL
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    # Strip markdown bold/heading markers
    text = re.sub(r"[#*`]", "", text)
    return text.encode("latin-1", errors="ignore").decode("latin-1")


def _build_pdf_bytes(title: str, content: str) -> bytes:
    """Builds a clean multi-page PDF using reportlab if installed, or pure-Python multi-page PDF fallback."""
    clean_title = _normalize_pdf_text(title).strip() or "VoyagerAI Travel Itinerary"
    clean_content = _normalize_pdf_text(content)

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        _, height = A4
        y = height - 50

        c.setFont("Helvetica-Bold", 14)
        c.drawString(45, y, clean_title[:85])
        y -= 26

        c.setFont("Helvetica", 9.5)
        for raw_line in clean_content.splitlines():
            line = raw_line.strip()
            if not line:
                y -= 8
                continue
            while len(line) > 95:
                c.drawString(45, y, line[:95])
                line = line[95:]
                y -= 13
                if y < 50:
                    c.showPage()
                    c.setFont("Helvetica", 9.5)
                    y = height - 50
            c.drawString(45, y, line)
            y -= 13
            if y < 50:
                c.showPage()
                c.setFont("Helvetica", 9.5)
                y = height - 50

        c.save()
        return buf.getvalue()
    except ImportError:
        wrapped_lines = []
        for raw_line in f"{clean_title}\n\n{clean_content}".splitlines():
            line = raw_line.strip()
            if not line:
                wrapped_lines.append("")
                continue
            while len(line) > 92:
                wrapped_lines.append(line[:92])
                line = line[92:]
            wrapped_lines.append(line)

        lines = wrapped_lines[:56]
        escaped = [
            ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            for ln in lines
        ]
        tj_ops = "\n".join(f"({ln}) Tj T*" for ln in escaped)
        stream = f"BT /F1 9.5 Tf 40 780 Td 13 TL {tj_ops} ET"
        pdf = (
            "%PDF-1.4\n"
            "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
            "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
            f"5 0 obj << /Length {len(stream)} >> stream\n{stream}\nendstream endobj\n"
            "xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
            "0000000115 00000 n \n0000000241 00000 n \n0000000311 00000 n \n"
            "trailer << /Size 6 /Root 1 0 R >>\nstartxref\n"
            f"{365 + len(stream)}\n%%EOF"
        )
        return pdf.encode("latin-1")


# --------------------------------------------------
# API SCHEMAS & ROUTES
# --------------------------------------------------

class WatchPriceRequest(BaseModel):
    origin: str = Field(..., min_length=2)
    destination: str = Field(..., min_length=2)
    depart_date: str
    return_date: Optional[str] = None
    booked_flight_price: Optional[float] = None
    target_budget: Optional[float] = None
    hotel_budget: Optional[float] = None
    preferences: Optional[str] = None


class ItineraryExportRequest(BaseModel):
    trip_title: Optional[str] = None
    itinerary_text: Optional[str] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    itinerary_markdown: Optional[str] = None

    def resolved_title(self) -> str:
        if self.trip_title and self.trip_title.strip():
            return self.trip_title.strip()
        if self.origin and self.destination:
            return f"VoyagerAI Trip Plan: {self.origin.strip()} -> {self.destination.strip()}"
        return "VoyagerAI Travel Itinerary"

    def resolved_body(self) -> str:
        body = self.itinerary_text or self.itinerary_markdown or ""
        if not body.strip():
            raise HTTPException(status_code=400, detail="Itinerary content is empty.")
        return body


def register_service_routes(get_db_conn: Callable[[], Optional[aiosqlite.Connection]]) -> APIRouter:
    router = APIRouter(tags=["Travel Services"])

    @router.get("/go/book")
    async def affiliate_booking_redirect(
        url: str = Query(..., description="Target hotel/flight/activity booking URL"),
        source: str = Query("web_search", description="Feature where link was clicked"),
        user_id: Optional[str] = Query(None),
    ):
        parsed = urlparse(url)
        host = parsed.netloc.lower().split(":")[0]
        host_allowed = any(host == h or host.endswith(f".{h}") for h in ALLOWED_AFFILIATE_HOSTS)

        if parsed.scheme not in ("http", "https") or not host_allowed:
            raise HTTPException(status_code=400, detail="Unsupported booking destination URL.")

        partner_url, partner = await resolve_affiliate_url_async(url, sub_id=source)

        db = get_db_conn()
        if db is not None:
            try:
                await db.execute(
                    """
                    INSERT INTO affiliate_clicks (
                        user_id, partner, destination_url, partner_url, source_feature, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, partner, url, partner_url, source, time.time()),
                )
                await db.commit()
            except Exception as err:
                print(f"[AffiliateRedirect] Click log error: {err}")

        return RedirectResponse(url=partner_url, status_code=302)

    @router.post("/watch-price")
    async def create_price_watch(
        req: WatchPriceRequest,
        current_user: Dict[str, str] = Depends(get_current_user),
    ):
        db = get_db_conn()
        if db is None:
            raise HTTPException(status_code=503, detail="Database not ready.")

        budget_val = req.booked_flight_price or req.target_budget
        if not budget_val or budget_val <= 0:
            raise HTTPException(status_code=400, detail="A valid target budget is required.")

        async with db.execute(
            "SELECT email FROM users WHERE user_id = ?",
            (current_user["user_id"],),
        ) as cur:
            row = await cur.fetchone()

        target_email = row[0] if row else current_user.get("email")
        if not target_email:
            raise HTTPException(status_code=400, detail="No registered email found for this account.")

        now = time.time()
        await db.execute(
            """
            INSERT INTO price_watches (
                user_id, email, origin, destination, depart_date, return_date,
                booked_flight_price, hotel_budget, preferences, is_active, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                current_user["user_id"],
                target_email,
                req.origin.strip(),
                req.destination.strip(),
                req.depart_date.strip(),
                req.return_date.strip() if req.return_date else None,
                float(budget_val),
                req.hotel_budget,
                req.preferences,
                now,
            ),
        )
        await db.commit()

        email_note = f"Notifications will be sent to {target_email}."
        try:
            await send_email_async(
                to_email=target_email,
                subject=f"Price & Hotel Alert Activated: {req.origin} -> {req.destination}",
                body_text=(
                    f"Hi {current_user['user_id']},\n\n"
                    f"We are now monitoring flight price drops and matching hotel offers for:\n"
                    f"- Route: {req.origin} -> {req.destination}\n"
                    f"- Dates: {req.depart_date}" + (f" to {req.return_date}" if req.return_date else " (One-way)") + "\n"
                    f"- Target Total Budget: INR {float(budget_val):,.0f}\n"
                    + (f"- Hotel Stay Budget: INR {req.hotel_budget:,.0f}\n" if req.hotel_budget else "")
                    + (f"- Preferences: {req.preferences}\n" if req.preferences else "")
                    + "\nYou will receive an email alert as soon as fares drop or matching hotel deals open up.\n"
                    "— VoyagerAI"
                ),
            )
        except Exception as err:
            email_note = f"Watch saved for {target_email}, but confirmation email failed ({err})."

        return {
            "message": f"Price-drop & hotel offer alerts activated! {email_note}"
        }

    @router.get("/watch-price")
    async def list_price_watches(current_user: Dict[str, str] = Depends(get_current_user)):
        db = get_db_conn()
        async with db.execute(
            """
            SELECT rowid, origin, destination, depart_date, return_date,
                   booked_flight_price, hotel_budget, preferences, COALESCE(is_active, 1)
            FROM price_watches
            WHERE user_id = ? AND is_active = 1
            ORDER BY rowid DESC
            """,
            (current_user["user_id"],),
        ) as cur:
            rows = await cur.fetchall()

        return {
            "watches": [
                {
                    "id": r[0],
                    "origin": r[1],
                    "destination": r[2],
                    "depart_date": r[3],
                    "return_date": r[4],
                    "target_budget": r[5],
                    "hotel_budget": r[6],
                    "preferences": r[7],
                    "is_active": bool(r[8]),
                }
                for r in rows
            ]
        }

    @router.delete("/watch-price/{watch_id}")
    async def disable_price_watch(
        watch_id: int,
        current_user: Dict[str, str] = Depends(get_current_user),
    ):
        db = get_db_conn()
        await db.execute(
            "UPDATE price_watches SET is_active = 0 WHERE rowid = ? AND user_id = ?",
            (watch_id, current_user["user_id"]),
        )
        await db.commit()
        return {"message": "Price watch deactivated."}

    @router.post("/email-itinerary")
    @router.post("/itinerary/email")
    async def email_itinerary(
        req: ItineraryExportRequest,
        current_user: Dict[str, str] = Depends(get_current_user),
    ):
        db = get_db_conn()
        async with db.execute(
            "SELECT email FROM users WHERE user_id = ?",
            (current_user["user_id"],),
        ) as cur:
            row = await cur.fetchone()

        target_email = row[0] if row else current_user.get("email")
        if not target_email:
            raise HTTPException(status_code=400, detail="No registered email found for this user.")

        title = req.resolved_title()
        body = req.resolved_body()

        try:
            await send_email_async(
                to_email=target_email,
                subject=f"Your VoyagerAI Itinerary: {title}",
                body_text=f"Hi {current_user['user_id']},\n\nHere is your saved travel itinerary:\n\n{body}",
            )
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"Email delivery failed: {err}")

        return {"message": f"Itinerary sent to {target_email}!"}

    @router.post("/download-pdf")
    @router.post("/itinerary/download-pdf")
    async def download_itinerary_pdf(
        req: ItineraryExportRequest,
        current_user: Dict[str, str] = Depends(get_current_user),
    ):
        title = req.resolved_title()
        body = req.resolved_body()
        pdf_bytes = await asyncio.to_thread(_build_pdf_bytes, title, body)
        filename = re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_") or "VoyagerAI_Itinerary"
        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
        )

    return router