"""Small centralized English/Hindi translation helpers for the Streamlit UI."""

from html import escape
from html.parser import HTMLParser

import streamlit as st

from frontend.translations_hi import HINDI

LANGUAGES = {"en": "English", "hi": "हिन्दी"}
LANGUAGE_KEY = "ui_language"


def current_language() -> str:
    value = st.session_state.get(LANGUAGE_KEY, "en")
    return value if value in LANGUAGES else "en"


def t(text: str, **values) -> str:
    """Translate an English source string and safely fall back when absent."""
    source = text
    decoration = ""
    for prefix in ("### ", "## ", "**"):
        if source.startswith(prefix) and (prefix != "**" or source.endswith("**")):
            decoration = prefix
            source = source[len(prefix):]
            if prefix == "**":
                source = source[:-2]
            break
    translated = HINDI.get(source, source) if current_language() == "hi" else source
    translated = f"{decoration}{translated}{'**' if decoration == '**' else ''}"
    return translated.format(**values) if values else translated


def _persist_language(widget_key: str) -> None:
    st.session_state[LANGUAGE_KEY] = st.session_state[widget_key]


def language_selector(widget_key: str) -> None:
    """Render a selector while storing the language independently of page widgets."""
    if widget_key not in st.session_state:
        st.session_state[widget_key] = current_language()
    st.selectbox(
        t("Language / भाषा"),
        list(LANGUAGES),
        key=widget_key,
        format_func=LANGUAGES.get,
        on_change=_persist_language,
        args=(widget_key,),
    )


class _LocalizingHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        rendered = "".join(f' {name}="{escape(value or "", quote=True)}"' for name, value in attrs)
        self.parts.append(f"<{tag}{rendered}>")

    def handle_startendtag(self, tag, attrs):
        rendered = "".join(f' {name}="{escape(value or "", quote=True)}"' for name, value in attrs)
        self.parts.append(f"<{tag}{rendered} />")

    def handle_endtag(self, tag):
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        stripped = data.strip()
        if stripped:
            start = data.find(stripped)
            end = start + len(stripped)
            self.parts.append(data[:start] + escape(t(stripped), quote=False) + data[end:])
        else:
            self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")

    def handle_comment(self, data):
        self.parts.append(f"<!--{data}-->")


def localize_html(fragment: str) -> str:
    """Translate exact English text nodes in a trusted, static HTML fragment."""
    parser = _LocalizingHTMLParser()
    parser.feed(fragment)
    parser.close()
    return "".join(parser.parts)
