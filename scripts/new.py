from string import Template
from pathlib import Path
import io
from datetime import date

from rich import print
from rich.prompt import Prompt
from slugify import slugify
from ruamel.yaml import YAML


yaml = YAML()
yaml.indent(mapping=2, sequence=4, offset=2)

template = Template("""---
$tags
date: $date
$categories
---

# $title
""")

def to_yaml_string(data: dict) -> str:
    buffer = io.StringIO()
    yaml.dump(data, buffer)
    return buffer.getvalue()


def main():
    CWD = Path(__file__).parent.parent
    POSTS_DIR = CWD / "website/posts"
    POSTS_DIR.mkdir(exist_ok=True, parents=True)
    today = date.today()
    today_str = today.strftime("%Y-%m-%d")

    title = Prompt.ask("Enter blog post name")
    filename = f"{today_str}-{slugify(title)}.md"
    tags = Prompt.ask("Tags (comma-separated)")
    tags = [tag.strip() for tag in tags.split(",")]
    categories = Prompt.ask("Categories (comma-separated)")
    categories = [category.strip() for category in categories.split(",")]
    contents = template.substitute(
        date=today_str,
        title=title,
        tags=to_yaml_string({"tags": tags}),
        categories=to_yaml_string({"categories": categories}),
    )
    (POSTS_DIR / filename).write_text(contents)


if __name__ == "__main__":
    main()
