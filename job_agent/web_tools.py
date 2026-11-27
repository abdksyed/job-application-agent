"""Web tools built on the TinyFish SDK.

CrewAI has no TinyFish integration, so we write two small tools ourselves.
The @tool decorator turns a normal function into a tool:
  - the name in @tool("...") is what the agent sees
  - the docstring tells the agent when to use it
  - the type hints become the input schema

All web access in the project goes through these two tools. In the browser
agents class we add a third tool that reads pages behind a login (LinkedIn),
and nothing else in the flow has to change.
"""

from crewai.tools import tool
from tinyfish import TinyFish

from job_agent import config

MAX_PAGE_CHARS = 8000  # long pages cost tokens; the first part has what we need

_client = None


def _tinyfish() -> TinyFish:
    global _client
    if _client is None:
        _client = TinyFish(api_key=config.TINYFISH_API_KEY)
    return _client


@tool("search_web")
def search_web(query: str) -> str:
    """Search the web. Returns up to 10 results with title, url and a short snippet.
    Use it to find job postings and company pages."""
    response = _tinyfish().search.query(query=query)
    lines = []
    for r in response.results[:10]:
        snippet = (r.snippet or "").replace("\n", " ")[:250]
        lines.append(f"- {r.title}\n  url: {r.url}\n  {snippet}")
    return "\n".join(lines) or "No results."


@tool("read_page")
def read_page(url: str) -> str:
    """Read one web page and return its text as markdown.
    Use it on a job posting to get the full description, or on a company page."""
    response = _tinyfish().fetch.get_contents(urls=[url], format="markdown")
    if not response.results:
        errors = getattr(response, "errors", None)
        return f"Could not read {url}. {errors or ''}"
    page = response.results[0]
    text = page.text or ""
    if len(text) < 200 and "sign in" in text.lower():
        return f"{url} needs a login. This tool cannot read it."
    return f"# {page.title}\nfinal url: {page.final_url}\n\n{text[:MAX_PAGE_CHARS]}"
