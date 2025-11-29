# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python-based book translation pipeline that converts Spanish literary texts into bilingual (Spanish-Russian) format using OpenAI's GPT-4 via PydanticAI. The project processes books by extracting paragraphs, cleaning and translating them, and generating dual-language markdown output.

## Core Processing Pipeline

The translation workflow follows three sequential steps:

1. **Extract** (`extract_paragraphs.py`): Parses markdown files, splits content by `* * *` separators into paragraphs, outputs `paragraphs.json`
2. **Translate** (`translate_paragraphs.py`): Two-stage AI processing:
   - Cleaning agent: Removes special characters and encoding errors (preserves proper Spanish diacritics)
   - Translation agent: Translates to Russian with automatic refinement step
3. **Generate** (`generate_markdown.py`): Creates bilingual markdown with RU text followed by ES text, separated by `* * *`

## Commands

### Environment Setup
```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies (uv or pip)
uv pip install -e .
# OR
pip install -e .

# Set OpenAI API key (required)
export OPENAI_API_KEY='your-api-key'
```

### Processing Pipeline
```bash
# Step 1: Extract paragraphs from source book
python extract_paragraphs.py

# Step 2: Translate (full run)
python translate_paragraphs.py

# Step 2 variants:
# - Limit processing to first N paragraphs
python translate_paragraphs.py --limit 100

# - Adjust concurrency (default: 10 simultaneous API calls)
python translate_paragraphs.py --concurrency 5

# - Change batch save frequency (default: every 10 items)
python translate_paragraphs.py --batch-size 20

# - Retry only failed translations marked with [TRANSLATION FAILED]
python translate_paragraphs.py --retry-failed

# Step 3: Generate final bilingual markdown
python generate_markdown.py
```

## Architecture

### AI Agent System (PydanticAI)
The translation script uses two specialized agents with structured output:

- **cleaning_agent**: Model `gpt-4o`, returns `CleanedText(text: str)`
  - Removes encoding errors (Ø, œ, Æ)
  - Preserves Spanish diacritics (á, é, í, ó, ú, ñ, ü, ¿, ¡)
  - Normalizes whitespace

- **translation_agent**: Model `gpt-4o`, returns `TranslationResult(translation: str)`
  - Two-step process: initial translation → refinement
  - Optimizes for literary style and natural Russian phrasing
  - Returns only final refined output

### Concurrency Architecture
`translate_paragraphs.py` uses async/await with semaphore-controlled concurrency:

- **Semaphore**: Limits parallel API requests (default: 10)
- **ProcessingState**: Thread-safe counters for success/failed tracking
- **Batch saves**: Periodic writes to `subtitles.json` (default: every 10 items)
- **Retry logic**: 3 attempts with exponential backoff (2^attempt seconds)
- **Failed items**: Marked with `[TRANSLATION FAILED]` in output, can be retried with `--retry-failed`

### Data Flow
```
markdown → paragraphs.json → subtitles.json → output.md
(Spanish)   (array of ES)     (array of {ES, RU})  (bilingual)
```

### File Formats

**paragraphs.json**: Array of Spanish strings
```json
["Paragraph 1...", "Paragraph 2..."]
```

**subtitles.json**: Array of objects with ES and RU fields
```json
[
  {"ES": "Spanish text", "RU": "Russian translation"},
  {"ES": "Another paragraph", "RU": "[TRANSLATION FAILED]"}
]
```

**output.md**: Alternating RU/ES paragraphs separated by `* * *`
```
Russian translation

Spanish original text

* * *

Next Russian translation
...
```

## Important Notes

- Source books are expected to use `* * *` as paragraph separators
- The cleaning agent must preserve Spanish diacritics while removing encoding artifacts
- Translation uses a two-pass approach (translate → refine) for higher quality
- Progress is saved incrementally via batch saves to prevent data loss on interruption
- Failed translations can be retried independently without reprocessing successful ones
- Default concurrency of 10 balances speed with API rate limits
