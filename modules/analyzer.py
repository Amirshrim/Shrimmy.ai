"""
analyzer.py — GPT-4o-powered highlight identification and content generation.

Sends the timestamped transcript to OpenAI GPT-4o and asks it to:
  - Identify 5-7 high-impact moments (emotional peaks, controversy, key insights)
  - For each: produce a headline, 100-150 word mini-article, key quote, and timestamps

Uses GPT-4o's native JSON mode (response_format={"type": "json_object"}) for
guaranteed valid JSON output — no regex fallback needed.
"""

import json
from openai import OpenAI


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are an expert podcast content strategist and viral-content editor.
Your job is to analyze podcast transcripts and identify the most compelling,
share-worthy moments that will perform well on social media platforms
(YouTube Shorts, TikTok, Instagram Reels, Twitter/X, LinkedIn).

High-impact moments are defined by:
- Emotional peaks: moments of laughter, surprise, vulnerability, or strong conviction
- Controversial or counter-intuitive statements that challenge conventional wisdom
- Actionable insights, surprising statistics, or quotable wisdom
- Story climaxes or dramatic revelations
- Concrete takeaways that provide immediate value

You MUST respond with a valid JSON object only. No preamble, no explanation outside the JSON.
"""

USER_PROMPT_TEMPLATE = """\
Below is a timestamped transcript of a podcast episode. Each line follows the format:
[HH:MM:SS → HH:MM:SS] <text>

TRANSCRIPT:
{transcript}

---

Task: Identify exactly {num_highlights} high-impact moments that would make excellent short-form clips
(ideally 60-180 seconds each, though you may go up to 5 minutes for exceptional content).

For each highlight return:
  - "rank"       : integer 1 through {num_highlights} (1 = most viral potential)
  - "headline"   : a catchy, social-media-optimized title (max 12 words)
  - "start_time" : clip start in HH:MM:SS format
  - "end_time"   : clip end in HH:MM:SS format
  - "quote"      : the single most powerful sentence from the segment (verbatim)
  - "article"    : a 100-150 word mini-article summarizing the insight and why it matters
  - "reason"     : 1-2 sentences explaining why this moment is high-impact
  - "platforms"  : list of 2-3 best platforms for this clip (e.g. ["YouTube Shorts", "LinkedIn"])

Return your answer as a single JSON object with key "highlights" containing an array of the above.

Example structure (for reference only — do NOT echo this back):
{{
  "highlights": [
    {{
      "rank": 1,
      "headline": "The Counterintuitive Secret to Doubling Productivity",
      "start_time": "00:12:34",
      "end_time": "00:15:10",
      "quote": "The moment I stopped optimizing for output, my output doubled.",
      "article": "...",
      "reason": "Strong counter-intuitive hook with a concrete outcome claim.",
      "platforms": ["YouTube Shorts", "LinkedIn", "Twitter/X"]
    }}
  ]
}}
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _hms_to_seconds(hms: str) -> float:
    """Convert 'HH:MM:SS' → float seconds."""
    parts = hms.strip().split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    elif len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(parts[0])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_transcript(
    formatted_transcript: str,
    api_key: str,
    model: str = "gpt-4o",
    max_tokens: int = 4096,
    num_highlights: int = 6,
) -> list[dict]:
    """
    Send the formatted transcript to GPT-4o and extract highlight metadata.

    Parameters
    ----------
    formatted_transcript : str
        Output of transcriber.format_transcript_for_llm()
    api_key : str
        OpenAI API key.
    model : str
        OpenAI model ID (default: gpt-4o).
    max_tokens : int
        Max tokens for the completion.
    num_highlights : int
        Exact number of highlights to identify (default: 6).

    Returns
    -------
    list[dict]
        List of highlight dicts, each containing:
          rank, headline, start_time, end_time, start_seconds, end_seconds,
          quote, article, reason, platforms
    """
    client = OpenAI(api_key=api_key)

    user_message = USER_PROMPT_TEMPLATE.format(
        transcript=formatted_transcript,
        num_highlights=num_highlights,
    )

    print(f"[analyzer] Sending transcript ({len(formatted_transcript)} chars) to {model}...")

    response = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},   # GPT-4o native JSON mode
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": user_message},
        ],
    )

    raw_content = response.choices[0].message.content
    print(f"[analyzer] Received response ({len(raw_content)} chars). Parsing JSON...")

    parsed     = json.loads(raw_content)           # guaranteed valid JSON
    highlights = parsed.get("highlights", [])

    # Enrich each highlight with float seconds for easy clip editing
    enriched = []
    for h in highlights:
        h["start_seconds"] = _hms_to_seconds(h.get("start_time", "00:00:00"))
        h["end_seconds"]   = _hms_to_seconds(h.get("end_time",   "00:00:00"))
        h["duration_s"]    = h["end_seconds"] - h["start_seconds"]
        enriched.append(h)

    # Sort by rank (most viral first)
    enriched.sort(key=lambda x: x.get("rank", 99))

    print(f"[analyzer] Identified {len(enriched)} highlights.")
    return enriched
