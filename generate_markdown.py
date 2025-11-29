#!/usr/bin/env python3
import json

# Read the subtitles JSON file
with open('subtitles_48.json', 'r', encoding='utf-8') as f:
    subtitles = json.load(f)

# Generate the markdown content
markdown_lines = []

for i, item in enumerate(subtitles):
    # Add RU text
    markdown_lines.append(item['ES'])
    # Add blank line
    markdown_lines.append('')
    # Add ES text
    markdown_lines.append(item['EN'])

    # Add separator between items (but not after the last item)
    if i < len(subtitles) - 1:
        markdown_lines.append('')
        markdown_lines.append('* * *')
        markdown_lines.append('')

# Write to output.md
with open('output_48.md', 'w', encoding='utf-8') as f:
    f.write('\n'.join(markdown_lines))

print(f"Successfully created output_48.md with {len(subtitles)} entries")
