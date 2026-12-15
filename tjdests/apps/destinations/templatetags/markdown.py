import mistune
from pygments import highlight
from pygments.formatters import html
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from django import template

register = template.Library()


class HighlightRenderer(mistune.HTMLRenderer):
    def block_code(self, code, info=None):
        if info:
            try:
                lexer = get_lexer_by_name(info, stripall=True)
            except ClassNotFound:
                pass
            else:
                return highlight(code, lexer, html.HtmlFormatter())
        return "<pre><code>" + mistune.escape(code) + "</code></pre>"


@register.filter(name="markdown")
def convert_markdown(text: str):
    markdown = mistune.create_markdown(
        renderer=HighlightRenderer(),
        plugins=["footnotes", "strikethrough", "table"],
        escape=True,
    )
    return markdown(text)
