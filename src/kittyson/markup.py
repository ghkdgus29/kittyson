"""Plain text out of the HTML and the wikitext that the Wikimedia sites answer with."""

import html
import re


def text_of(markup: str) -> str:
    """HTML without its tags, on one line."""
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def plain(wikitext: str) -> str:
    """One line of wikitext the way a reader sees it, without footnotes and templates."""
    text = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?(</ref>|$)", "", wikitext)
    while text != (text := re.sub(r"\{\{[^{}]*\}\}", "", text)):  # a template can hold another
        pass
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)  # [[page|shown]]
    text = re.sub(r"\[\S+ ([^\]]*)\]", r"\1", text)                # [https://… shown]
    return text_of(re.sub(r"'{2,}", "", text))                     # ''italic'', '''bold'''
