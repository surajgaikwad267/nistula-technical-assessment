# Nistula Technical Assessment — Suraj Gaikwad

## Overview

A FastAPI backend that receives guest messages from multiple channels, normalises them into a unified schema, uses Claude AI to draft a reply, and returns the reply with a confidence score and recommended action.

---

## Project Structure

```
nistula-technical-assessment/
├── src/
│   └── main.py          # FastAPI app — webhook endpoint + all logic
├── schema.sql           # Part 2 — PostgreSQL schema with comments
├── thinking.md          # Part 3 — Written answers
├── requirements.txt
├── .env.example         # Template — copy to .env with your API key
├── .gitignore
└── README.md
```

---

## Setup Instructions

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/nistula-technical-assessment.git
cd nistula-technical-assessment
```

### 2. Create and activate virtual environment
```bash
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
```bash
cp .env.example .env
# Open .env and add your Anthropic API key
```

Your `.env` file should look like:
```
ANTHROPIC_API_KEY=sk-ant-api03-...
```

### 5. Run the server
```bash
uvicorn src.main:app --reload
```

Server runs at: `http://localhost:8000`

Interactive API docs at: `http://localhost:8000/docs`

---

## Testing the Endpoint

### Test 1 — Availability + pricing query (WhatsApp)
```bash
curl -X POST http://localhost:8000/webhook/message \
  -H "Content-Type: application/json" \
  -d '{
    "source": "whatsapp",
    "guest_name": "Rahul Sharma",
    "message": "Is the villa available from April 20 to 24? What is the rate for 2 adults?",
    "timestamp": "2026-05-05T10:30:00Z",
    "booking_ref": "NIS-2024-0891",
    "property_id": "villa-b1"
  }'
```

### Test 2 — Complaint (triggers escalate)
```bash
curl -X POST http://localhost:8000/webhook/message \
  -H "Content-Type: application/json" \
  -d '{
    "source": "airbnb",
    "guest_name": "Priya Mehta",
    "message": "The AC is not working and it is very hot. This is unacceptable. I want a refund.",
    "timestamp": "2026-05-06T03:15:00Z",
    "property_id": "villa-b1"
  }'
```

### Test 3 — Post check-in WiFi query
```bash
curl -X POST http://localhost:8000/webhook/message \
  -H "Content-Type: application/json" \
  -d '{
    "source": "direct",
    "guest_name": "Ankit Joshi",
    "message": "Hi, what is the WiFi password? Also what time is checkout?",
    "timestamp": "2026-05-07T09:00:00Z",
    "booking_ref": "NIS-2024-0910",
    "property_id": "villa-b1"
  }'
```

---

## Confidence Scoring Logic

Confidence represents how safe it is to auto-send the AI-drafted reply without human review.

### Base score by query type

| Query Type | Base Score | Reasoning |
|---|---|---|
| `post_sales_checkin` | 0.93 | Factual answers from property data — WiFi, check-in time |
| `pre_sales_availability` | 0.90 | Clear yes/no from availability data |
| `general_enquiry` | 0.82 | Mostly factual, mild ambiguity |
| `pre_sales_pricing` | 0.78 | Rate calculations involved — better to verify |
| `special_request` | 0.70 | Requires coordination, human judgment helpful |
| `complaint` | 0.45 | Always needs human — empathy and resolution decisions |

### Adjustments
- **−0.10** if reply is very short (under 100 chars) — may be incomplete
- **+0.02** if reply starts with a proper greeting — well-formed response

### Action thresholds

| Score | Action |
|---|---|
| ≥ 0.85 | `auto_send` — safe to send without review |
| 0.60–0.84 | `agent_review` — human should review before sending |
| < 0.60 or complaint | `escalate` — requires immediate human handling |

---

## API Reference

### POST `/webhook/message`

**Request:**
```json
{
  "source": "whatsapp",
  "guest_name": "Rahul Sharma",
  "message": "Is the villa available from April 20 to 24?",
  "timestamp": "2026-05-05T10:30:00Z",
  "booking_ref": "NIS-2024-0891",
  "property_id": "villa-b1"
}
```

**Response:**
```json
{
  "message_id": "a1b2c3d4-...",
  "query_type": "pre_sales_availability",
  "drafted_reply": "Hi Rahul! Great news...",
  "confidence_score": 0.90,
  "action": "auto_send"
}
```

### GET `/health`
Returns server status and current UTC timestamp.

---

## Environment Variables

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Your Anthropic API key — never commit this |
