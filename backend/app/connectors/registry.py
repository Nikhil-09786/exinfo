"""Add a platform by writing a connector and adding it here."""
from app.connectors.feeds import RSSConnector, YouTubeConnector
from app.connectors.reddit import RedditConnector

CONNECTORS = {c.platform: c for c in (RedditConnector(), YouTubeConnector(), RSSConnector())}
