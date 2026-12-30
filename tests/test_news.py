from edith.tools.live import parse_news

FEED = b"""<rss><channel>
<item><title>Older [x]</title><link>https://a.example</link><pubDate>Mon, 07 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Newer</title><link>https://b.example</link><pubDate>Tue, 29 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_newest_headline_first_with_links():
    result = parse_news(FEED)
    assert result["headlines"][0] == {"date": "29 December 2026", "title": "Newer"}
    assert result["sources"][1] == "[Older (x)](https://a.example)"


def test_empty_feed_is_an_error():
    assert "error" in parse_news(b"<rss><channel/></rss>")
