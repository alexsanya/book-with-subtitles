#!/usr/bin/env python3
"""
Extract paragraphs from E.M. Cioran's markdown file and save as JSON array.

Paragraphs are separated by '* * *' in the source file.
Output is written to paragraphs.json with UTF-8 encoding.
"""

import json
from pathlib import Path


def extract_paragraphs(input_file: str, output_file: str) -> None:
    """
    Read markdown file, split by '* * *' separator, and save as JSON array.

    Args:
        input_file: Path to the input markdown file
        output_file: Path to the output JSON file
    """
    # Read the input file with UTF-8 encoding
    input_path = Path(input_file)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    content = input_path.read_text(encoding='utf-8')

    # Split by the separator '* * *'
    # The separator can appear on its own line or inline within text
    # We'll use a regex-like approach: split by ' * * * ' (with spaces around it)
    import re

    # Replace all variations of the separator with a unique delimiter
    # Handle both '\n* * *\n' (on its own line) and ' * * * ' (inline)
    content = re.sub(r'\s*\*\s*\*\s*\*\s*', '\n__SEPARATOR__\n', content)

    # Split by the unique delimiter
    paragraphs = content.split('__SEPARATOR__')

    # Clean up each paragraph: strip whitespace and filter empty ones
    cleaned_paragraphs = []
    for paragraph in paragraphs:
        cleaned = paragraph.strip()
        if cleaned:  # Only include non-empty paragraphs
            cleaned_paragraphs.append(cleaned)

    # Write to JSON file with proper formatting
    output_path = Path(output_file)
    with output_path.open('w', encoding='utf-8') as f:
        json.dump(cleaned_paragraphs, f, ensure_ascii=False, indent=2)

    print(f"✓ Extracted {len(cleaned_paragraphs)} paragraphs")
    print(f"✓ Output written to: {output_file}")


if __name__ == "__main__":
    input_file = "em-cioran-del-incoveniente-de-haber-nacido.md"
    output_file = "paragraphs.json"

    try:
        extract_paragraphs(input_file, output_file)
    except Exception as e:
        print(f"Error: {e}")
        exit(1)
