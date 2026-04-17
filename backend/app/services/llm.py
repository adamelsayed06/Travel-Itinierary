"""
Two-pass OpenAI itinerary generation.

Pass 1 — Extraction: identify and rank locations, restaurants, activities from transcripts.
Pass 2 — Generation: produce structured day-by-day + category itinerary JSON.
"""
import json

from openai import OpenAI

from app.config import settings

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.openai_api_key)
    return _client


def generate_itinerary(videos: list[dict]) -> dict:
    """
    videos: list of dicts with keys: title, transcript, raw_metadata
    Returns the itinerary dict matching the schema:
    {
      "destination": str,
      "days": [{ "day": int, "theme": str, "slots": [{ "time": str, "place": str, "type": str, "why": str }] }],
      "categories": { "restaurants": [...], "activities": [...], "neighborhoods": [...], "stays": [...] }
    }
    """
    transcript_block = _build_transcript_block(videos)

    # Pass 1: Extract and rank mentions
    mentions = _extract_mentions(transcript_block)

    # Pass 2: Generate structured itinerary
    return _generate_from_mentions(mentions, transcript_block)


def _build_transcript_block(videos: list[dict]) -> str:
    parts = []
    for i, v in enumerate(videos, 1):
        title = v.get("title") or "Untitled"
        transcript = v.get("transcript") or "(no transcript)"
        parts.append(f"[Video {i}: {title}]\n{transcript}")
    return "\n\n".join(parts)


def _extract_mentions(transcript_block: str) -> str:
    response = _get_client().chat.completions.create(
        model="gpt-4o-mini",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": f"""You are analyzing travel content from social media videos.

Below are transcripts from a collection of travel videos a user saved. Extract every specific mention of:
- Restaurants, cafes, bars, food spots (with cuisine type if mentioned)
- Tourist attractions, landmarks, museums, viewpoints
- Neighborhoods, districts, areas
- Hotels, hostels, accommodation
- Activities (tours, experiences, day trips)

For each mention, note how many videos reference it (frequency) and any sentiment (excited, must-do, avoid, etc.).

Format your response as a structured list grouped by category. Be specific — include the exact name when given.

TRANSCRIPTS:
{transcript_block}""",
            }
        ],
    )
    return response.choices[0].message.content


def _generate_from_mentions(mentions: str, transcript_block: str) -> dict:
    response = _get_client().chat.completions.create(
        model="gpt-4o-mini",
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": f"""You are a travel itinerary planner. Using the extracted place mentions below (ranked by how often they appear across videos), create a personalized travel itinerary that reflects what the traveler found genuinely exciting online — not a generic tourist plan.

EXTRACTED MENTIONS (ranked by frequency/enthusiasm):
{mentions}

ORIGINAL VIDEO TRANSCRIPTS (for context):
{transcript_block}

Generate a JSON itinerary with this exact structure:
{{
  "destination": "<city/region name>",
  "days": [
    {{
      "day": 1,
      "theme": "<theme for the day>",
      "slots": [
        {{
          "time": "morning|afternoon|evening",
          "place": "<name>",
          "type": "activity|food|stay|neighborhood",
          "why": "<1 sentence — why this was in the videos, what made it stand out>"
        }}
      ]
    }}
  ],
  "categories": {{
    "restaurants": [{{ "name": "str", "why": "str" }}],
    "activities": [{{ "name": "str", "why": "str" }}],
    "neighborhoods": [{{ "name": "str", "why": "str" }}],
    "stays": [{{ "name": "str", "why": "str" }}]
  }}
}}

Rules:
- Prioritize places mentioned in multiple videos or with strong enthusiasm
- "why" fields must reference what the videos said, not generic descriptions
- Aim for 3-5 days unless the content clearly suggests a shorter/longer trip
- Only include real, specific places — no placeholders
- Return ONLY the JSON object, no markdown, no explanation""",
            }
        ],
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    return json.loads(raw)
