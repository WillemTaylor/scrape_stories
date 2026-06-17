# Unhinged Internet — Story Scraper

A personal Python tool that reads top posts from public Reddit communities to curate content for a YouTube channel.

## What This Does

This script reads publicly available top posts from a small set of subreddits (r/AmItheAsshole, r/tifu, r/AskReddit, r/relationship_advice, r/pettyrevenge, r/maliciouscompliance) using the Reddit Data API.

It collects the title and body text of highly upvoted posts from the past week, filters for quality and appropriateness, and saves them locally as JSON for use in a weekly video curation workflow.

## How It Works

1. Reads top posts from selected public subreddits via the Reddit Data API
2. Filters by minimum score threshold to ensure only genuinely popular posts are included
3. Removes any content that is NSFW, stickied, or video-only
4. Saves results locally to a JSON file
5. Generates a prompt file for script writing

No data is stored externally, shared with third parties, or used for any commercial data product. All content accessed is publicly available on Reddit.

## API Usage

- Accesses public subreddit listings only (`/r/{subreddit}/top.json`)
- Reads post titles and selftext only — no private data, no user data
- Runs once per week manually
- Fully respects rate limits with delays between requests
- Complies with Reddit's API terms regarding user agent identification

## Tech Stack

- Python 3.12
- PRAW (Python Reddit API Wrapper)
- Requests

## Personal Use Only

This is a personal hobby project. The scraped content is used solely to inform a weekly YouTube video. No data is redistributed, sold, or published in raw form. The tool does not post to Reddit, vote, or interact with the platform in any way beyond reading public posts.

## Author

Personal project — not affiliated with any commercial entity.
