import os
import uuid
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Nistula Guest Message Handler")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
CLAUDE_MODEL = "claude-sonnet-4-20250514"

# ─────────────────────────────────────────────
# PROPERTY CONTEXT (mock data from brief)
# ─────────────────────────────────────────────
PROPERTY_CONTEXT = {
    "villa-b1": """
Property: Villa B1, Assagao, North Goa
Bedrooms: 3 | Max guests: 6 | Private pool: Yes
Check-in: 2pm | Check-out: 11am
Base rate: INR 18,000 per night (up to 4 guests)
Extra guest charge: INR 2,000 per night per person
WiFi password: Nistula@2024
Caretaker: Available 8am to 10pm
Chef on call: Yes, pre-booking required
Availability April 20–24: Available
Cancellation: Free cancellation up to 7 days before check-in
"""
}

# ─────────────────────────────────────────────
# REQUEST / RESPONSE MODELS
# ─────────────────────────────────────────────
class InboundMessage(BaseModel):
    source: str
    guest_name: str
    message: str
    timestamp: str
    booking_ref: Optional[str] = None
    property_id: Optional[str] = None

class UnifiedMessage(BaseModel):
    message_id: str
    source: str
    guest_name: str
    message_text: str
    timestamp: str
    booking_ref: Optional[str] = None
    property_id: Optional[str] = None
    query_type: str

class WebhookResponse(BaseModel):
    message_id: str
    query_type: str
    drafted_reply: str
    confidence_score: float
    action: str

# ─────────────────────────────────────────────
# QUERY CLASSIFIER
# ─────────────────────────────────────────────
def classify_query(message: str) -> str:
    msg = message.lower()

    complaint_keywords = ["not working", "broken", "unacceptable", "refund",
                          "complaint", "unhappy", "disappointed", "terrible",
                          "no hot water", "no water", "no ac", "noise"]
    if any(k in msg for k in complaint_keywords):
        return "complaint"

    checkin_keywords = ["check in", "check-in", "checkout", "check out",
                        "wifi", "wi-fi", "password", "access", "key",
                        "arrival", "early check"]
    if any(k in msg for k in checkin_keywords):
        # Distinguish pre vs post sales
        if any(k in msg for k in ["early check", "early arrival"]):
            return "special_request"
        return "post_sales_checkin"

    availability_keywords = ["available", "availability", "free", "booked",
                              "vacancy", "dates", "april", "may", "june",
                              "july", "august", "september"]
    pricing_keywords = ["rate", "price", "pricing", "cost", "how much",
                        "charges", "adults", "nights", "tariff"]

    has_availability = any(k in msg for k in availability_keywords)
    has_pricing = any(k in msg for k in pricing_keywords)

    if has_availability and has_pricing:
        return "pre_sales_pricing"
    if has_pricing:
        return "pre_sales_pricing"
    if has_availability:
        return "pre_sales_availability"

    special_keywords = ["transfer", "airport", "taxi", "chef", "food",
                        "breakfast", "lunch", "dinner", "birthday", "anniversary",
                        "arrange", "request", "special"]
    if any(k in msg for k in special_keywords):
        return "special_request"

    return "general_enquiry"

# ─────────────────────────────────────────────
# CONFIDENCE SCORING LOGIC
# ─────────────────────────────────────────────
def calculate_confidence(query_type: str, reply: str) -> float:
    """
    Confidence is based on:
    1. Query type — some are inherently more complex/risky
    2. Reply length — very short replies may be incomplete
    3. Complaint type — always escalated regardless of score

    Base scores per query type:
    - post_sales_checkin: 0.93  (factual, specific answers from property data)
    - pre_sales_availability: 0.90  (clear data available)
    - general_enquiry: 0.82  (mostly factual, some ambiguity)
    - pre_sales_pricing: 0.78  (calculations involved, verify needed)
    - special_request: 0.70  (human judgment helpful)
    - complaint: 0.45  (always needs human — empathy + resolution)
    """
    base_scores = {
        "post_sales_checkin": 0.93,
        "pre_sales_availability": 0.90,
        "general_enquiry": 0.82,
        "pre_sales_pricing": 0.78,
        "special_request": 0.70,
        "complaint": 0.45,
    }

    score = base_scores.get(query_type, 0.75)

    # Penalise if reply is suspiciously short (may be incomplete)
    if len(reply) < 100:
        score -= 0.10

    # Small boost if reply is well-formed (has greeting + body)
    if reply.lower().startswith("hi") or reply.lower().startswith("dear"):
        score += 0.02

    return round(min(max(score, 0.0), 1.0), 2)

def determine_action(query_type: str, confidence: float) -> str:
    if query_type == "complaint":
        return "escalate"
    if confidence >= 0.85:
        return "auto_send"
    if confidence >= 0.60:
        return "agent_review"
    return "escalate"

# ─────────────────────────────────────────────
# CLAUDE API CALL
# ─────────────────────────────────────────────
async def get_claude_reply(unified: UnifiedMessage) -> str:
    property_info = PROPERTY_CONTEXT.get(
        unified.property_id or "villa-b1",
        PROPERTY_CONTEXT["villa-b1"]
    )

    system_prompt = f"""You are a warm, professional guest relations assistant for Nistula, 
a luxury villa brand in Goa. You draft replies to guest messages on behalf of the Nistula team.

PROPERTY INFORMATION:
{property_info}

GUIDELINES:
- Be warm, friendly, and professional
- Address the guest by their first name
- Be specific — use actual rates, times, and details from property info
- Keep replies concise (3–5 sentences for simple queries, more for complaints)
- For complaints: acknowledge, apologise sincerely, state immediate action being taken
- Never make up information not in the property context
- Sign off as "The Nistula Team"
"""

    user_prompt = f"""Guest message received via {unified.source}.

Guest name: {unified.guest_name}
Booking reference: {unified.booking_ref or "Not provided"}
Query type: {unified.query_type}
Message: {unified.message_text}

Please draft a reply to this guest message."""

    headers = {
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    payload = {
        "model": CLAUDE_MODEL,
        "max_tokens": 500,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            json=payload,
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Claude API error: {response.status_code} — {response.text}"
        )

    data = response.json()
    return data["content"][0]["text"]

# ─────────────────────────────────────────────
# WEBHOOK ENDPOINT
# ─────────────────────────────────────────────
@app.post("/webhook/message", response_model=WebhookResponse)
async def handle_message(payload: InboundMessage):
    # Validate source
    valid_sources = {"whatsapp", "booking_com", "airbnb", "instagram", "direct"}
    if payload.source not in valid_sources:
        raise HTTPException(status_code=400, detail=f"Invalid source. Must be one of: {valid_sources}")

    # Classify query
    query_type = classify_query(payload.message)

    # Normalise to unified schema
    unified = UnifiedMessage(
        message_id=str(uuid.uuid4()),
        source=payload.source,
        guest_name=payload.guest_name,
        message_text=payload.message,
        timestamp=payload.timestamp,
        booking_ref=payload.booking_ref,
        property_id=payload.property_id,
        query_type=query_type,
    )

    # Get Claude-drafted reply
    drafted_reply = await get_claude_reply(unified)

    # Score and determine action
    confidence = calculate_confidence(query_type, drafted_reply)
    action = determine_action(query_type, confidence)

    return WebhookResponse(
        message_id=unified.message_id,
        query_type=query_type,
        drafted_reply=drafted_reply,
        confidence_score=confidence,
        action=action,
    )

@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}
