import os
import json
import time
import urllib.request
import xml.etree.ElementTree as ET
from requests_oauthlib import OAuth1Session

FEED_URL = "https://archiveofourown.org/tags/24557565/feed.atom"
BLOG_NAME = "ao3feed-ateez.tumblr.com"
DEFAULT_TAGS = "ao3-feed, ateez fic, kpop rpf, ateez fanfic"
SEEN_FILE = "seen_ids.json"

ATOM_URL = "http://" + "www.w3.org" + "/2005/Atom"
TUMBLR_API_BASE = "https://" + "api." + "tumblr" + ".com/v2/blog/"
USER_AGENT = "AO3FeedTumblrBot/1.0 (+https://" + BLOG_NAME + ")"

def main():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            seen_ids = json.load(f)
    else:
        seen_ids = []

    is_first_run = len(seen_ids) == 0

    req = urllib.request.Request(
        FEED_URL,
        headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    ns = {"atom": ATOM_URL}
    entries = root.findall("atom:entry", ns)
    entries.reverse()

    if is_first_run:
        for entry in entries:
            entry_id = entry.find("atom:id", ns).text
            if entry_id and entry_id not in seen_ids:
                seen_ids.append(entry_id)
        with open(SEEN_FILE, "w") as f:
            json.dump(seen_ids, f)
        print(f"Initial run complete! Recorded {len(seen_ids)} existing fics.")
        return

    tumblr = OAuth1Session(
        os.environ["TUMBLR_CONSUMER_KEY"],
        client_secret=os.environ["TUMBLR_CONSUMER_SECRET"],
        resource_owner_key=os.environ["TUMBLR_TOKEN"],
        resource_owner_secret=os.environ["TUMBLR_TOKEN_SECRET"],
    )

    new_posts = 0
    for entry in entries:
        entry_id = entry.find("atom:id", ns).text
        if entry_id in seen_ids:
            continue

        title = entry.find("atom:title", ns).text or "Untitled"
        link_el = entry.find("atom:link", ns)
        url = link_el.attrib.get("href", "") if link_el is not None else ""
        summary_el = entry.find("atom:summary", ns)
        summary = summary_el.text if (summary_el is not None and summary_el.text) else ""
        author_el = entry.find("atom:author/atom:name", ns)
        author = author_el.text if (author_el is not None and author_el.text) else "Anonymous"

        body_html = f'<p><b><a href="{url}">{title}</a></b> by {author}</p>{summary}'

        res = tumblr.post(
            f"{TUMBLR_API_BASE}{BLOG_NAME}/post",
            data={
                "type": "text",
                "title": title,
                "body": body_html,
                "tags": DEFAULT_TAGS,
                "format": "html",
            },
        )

        if res.status_code == 201:
            seen_ids.append(entry_id)
            new_posts += 1
            time.sleep(2)
        else:
            print(f"Tumblr error ({res.status_code}): {res.text}")

    seen_ids = seen_ids[-200:]
    with open(SEEN_FILE, "w") as f:
        json.dump(seen_ids, f)
    print(f"Finished run. New posts published: {new_posts}")

if __name__ == "__main__":
    main()
