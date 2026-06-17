#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unhinged Internet — Story Scraper
Pulls viral stories from Reddit (AITA, TIFU, AskReddit) and other sources.
Filters by upvotes to ensure only genuinely viral content is used.
Keeps content platform-agnostic — no Reddit branding in videos.

Usage:
  python3 scrape_stories.py              # scrape top stories
  python3 scrape_stories.py --limit 20   # get 20 stories
"""

import json
import re
import time
import argparse
import logging
import requests
from datetime import datetime
from pathlib import Path

BASE_DIR   = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR    = BASE_DIR / "logs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "scraper.log",
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
)
log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36"
}

# Subreddits to scrape
SUBREDDITS = [
    {"name": "AmItheAsshole", "tag": "AITA",    "min_score": 5000},
    {"name": "tifu",          "tag": "TIFU",    "min_score": 5000},
    {"name": "AskReddit",     "tag": "ASK",     "min_score": 10000},
    {"name": "relationship_advice", "tag": "REL", "min_score": 3000},
    {"name": "pettyrevenge",  "tag": "REVENGE", "min_score": 3000},
    {"name": "entitledparents","tag": "EP",     "min_score": 3000},
    {"name": "maliciouscompliance","tag": "MC", "min_score": 3000},
]

# Words that would flag the video — remove references to Reddit
PLATFORM_WORDS = [
    "reddit", "subreddit", "upvote", "downvote", "karma",
    "OP here", "edit:", "tldr", "tl;dr"
]


def clean_text(text):
    """Clean story text for voiceover — remove Reddit-specific language."""
    if not text:
        return ""
    # Remove Reddit formatting
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)   # bold
    text = re.sub(r"\*(.+?)\*",     r"\1", text)   # italic
    text = re.sub(r"~~(.+?)~~",     r"\1", text)   # strikethrough
    text = re.sub(r"`(.+?)`",       r"\1", text)   # code
    text = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", text) # links
    text = re.sub(r"^>.*$", "", text, flags=re.MULTILINE) # quotes
    text = re.sub(r"http\S+", "", text)              # URLs
    # Remove platform references
    for word in PLATFORM_WORDS:
        text = re.sub(re.escape(word), "", text, flags=re.IGNORECASE)
    # Clean up whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def estimate_read_time(text):
    """Estimate voiceover duration in seconds (average 150 words/min)."""
    words = len(text.split())
    return int(words / 150 * 60)


def fetch_subreddit(subreddit, tag, min_score, limit=5):
    """Fetch top posts from a subreddit via Reddit's JSON API."""
    stories = []
    url = "https://www.reddit.com/r/{}/top.json".format(subreddit)
    params = {"t": "week", "limit": 25}

    try:
        r = requests.get(url, headers=HEADERS, params=params, timeout=15)
        if r.status_code != 200:
            log.warning("Reddit returned %s for r/%s", r.status_code, subreddit)
            return []

        posts = r.json().get("data", {}).get("children", [])
        for post in posts:
            data = post.get("data", {})

            # Filter criteria
            score = data.get("score", 0)
            if score < min_score:
                continue
            if data.get("stickied") or data.get("is_video"):
                continue
            if data.get("over_18"):
                continue

            title    = clean_text(data.get("title", ""))
            selftext = clean_text(data.get("selftext", ""))

            # Need actual story content, not just a title
            if len(selftext) < 200 and tag != "ASK":
                continue

            # For AskReddit, get top comments instead
            if tag == "ASK":
                selftext = fetch_top_comment(data.get("permalink", ""))

            if not selftext or len(selftext) < 100:
                continue

            duration = estimate_read_time(title + " " + selftext)

            stories.append({
                "title":    title,
                "body":     selftext,
                "tag":      tag,
                "score":    score,
                "duration": duration,
                "url":      "https://reddit.com" + data.get("permalink", ""),
                "source":   "r/{}".format(subreddit),
            })

            if len(stories) >= limit:
                break

        log.info("r/%s: %d stories", subreddit, len(stories))
        time.sleep(1)  # be polite to Reddit's API

    except Exception as e:
        log.error("Error fetching r/%s: %s", subreddit, e)

    return stories


def fetch_top_comment(permalink):
    """For AskReddit, fetch the top comment as the story content."""
    try:
        url = "https://www.reddit.com{}.json".format(permalink)
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return ""
        data = r.json()
        if len(data) < 2:
            return ""
        comments = data[1].get("data", {}).get("children", [])
        for comment in comments[:5]:
            body = clean_text(comment.get("data", {}).get("body", ""))
            if len(body) > 100:
                return body
    except Exception:
        pass
    return ""


def write_output(stories, date_str):
    """Save stories to JSON and generate a prompt file for Claude."""
    # JSON for pipeline use
    json_path = OUTPUT_DIR / "stories_{}.json".format(date_str)
    json_path.write_text(
        json.dumps(stories, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Prompt file for Claude script generation
    prompt_lines = [
        "Write punchy, engaging YouTube voiceover scripts for these viral internet stories.",
        "Rules:",
        "- Do NOT mention Reddit, subreddits, upvotes or any platform names",
        "- Frame stories as 'a story shared online' or 'someone posted this'",
        "- Keep each story introduction to 1-2 sentences max",
        "- Read the full story naturally, keeping the drama and key details",
        "- Add a brief 1-sentence reaction/commentary after each story",
        "- Use conversational British English tone",
        "- Separate each story with: [STORY BREAK]",
        "- Return only the script, nothing else",
        "",
        "STORIES:",
        "",
    ]

    for i, story in enumerate(stories, 1):
        prompt_lines += [
            "--- STORY {} ({}) ---".format(i, story["tag"]),
            "TITLE: {}".format(story["title"]),
            "CONTENT: {}".format(story["body"][:2000]),
            "",
        ]

    prompt_path = OUTPUT_DIR / "prompt_{}.txt".format(date_str)
    prompt_path.write_text("\n".join(prompt_lines), encoding="utf-8")

    return json_path, prompt_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=8,
                        help="Stories per subreddit (default: 8, total ~40)")
    args = parser.parse_args()

    date_str = datetime.now().strftime("%Y-%m-%d")
    log.info("--- Story scraper started ---")

    print("Unhinged Internet — Story Scraper")
    print("Fetching viral stories from multiple sources...\n")

    all_stories = []

    for sub in SUBREDDITS:
        print("Fetching r/{}...".format(sub["name"]))
        stories = fetch_subreddit(
            sub["name"], sub["tag"], sub["min_score"],
            limit=max(2, args.limit // len(SUBREDDITS))
        )
        all_stories.extend(stories)
        print("  {} stories".format(len(stories)))

    # Sort by score descending
    all_stories.sort(key=lambda x: x["score"], reverse=True)

    # Remove duplicates by title
    seen = set()
    unique = []
    for s in all_stories:
        key = s["title"][:40].lower()
        if key not in seen:
            seen.add(key)
            unique.append(s)

    print("\nTotal unique stories: {}".format(len(unique)))

    if not unique:
        print("No stories found. Reddit API may be rate limiting.")
        print("Try again in a few minutes.")
        return

    # Calculate total estimated duration
    total_secs = sum(s["duration"] for s in unique)
    print("Estimated total voiceover: {}m {}s".format(
        total_secs // 60, total_secs % 60
    ))

    json_path, prompt_path = write_output(unique, date_str)

    print("\nStories saved: {}".format(json_path))
    print("Claude prompt: {}".format(prompt_path))
    print("\nNext: paste prompt_{}.txt into Claude to generate the script".format(date_str))
    log.info("Scraper complete: %d stories", len(unique))


if __name__ == "__main__":
    main()
