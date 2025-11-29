# Book Translation Pipeline

A Python-based automated translation pipeline that converts Spanish literary texts into bilingual (Spanish-Russian) format using OpenAI's GPT-4 via PydanticAI.

## Features

- **Automated Extraction**: Parses markdown books into structured paragraphs
- **AI-Powered Translation**: Two-stage processing with cleaning and translation agents
- **Concurrent Processing**: Async architecture with configurable concurrency limits
- **Resilient Design**: Automatic retries, batch saves, and failed translation recovery
- **Bilingual Output**: Generates clean markdown with Russian translations and Spanish originals

## Prerequisites

- Python 3.8+
- OpenAI API key
- Virtual environment (recommended)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd book-with-subtitles
```

2. Create and activate virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
# Using uv (recommended)
uv pip install -e .

# OR using pip
pip install -e .
```

4. Set your OpenAI API key:
```bash
export OPENAI_API_KEY='your-api-key-here'
```

## Usage

### Basic Workflow

The translation process consists of three sequential steps:

#### 1. Extract Paragraphs
```bash
python extract_paragraphs.py
```
Parses the source markdown file and splits it into paragraphs (separated by `* * *`), outputting to `paragraphs.json`.

#### 2. Translate Content
```bash
python translate_paragraphs.py
```
Processes each paragraph through two AI agents:
- **Cleaning Agent**: Removes encoding errors while preserving Spanish diacritics
- **Translation Agent**: Translates to Russian with automatic refinement

Outputs to `subtitles.json`.

#### 3. Generate Bilingual Markdown
```bash
python generate_markdown.py
```
Creates the final bilingual output with Russian translations followed by Spanish originals, separated by `* * *`.

### Advanced Options

**Limit processing to first N paragraphs:**
```bash
python translate_paragraphs.py --limit 100
```

**Adjust concurrent API calls** (default: 10):
```bash
python translate_paragraphs.py --concurrency 5
```

**Change batch save frequency** (default: every 10 items):
```bash
python translate_paragraphs.py --batch-size 20
```

**Retry only failed translations:**
```bash
python translate_paragraphs.py --retry-failed
```

## Architecture

### AI Agent System

The project uses PydanticAI with two specialized agents:

- **Cleaning Agent** (GPT-4o)
  - Removes encoding artifacts (Ø, S, Æ)
  - Preserves Spanish diacritics (á, é, í, ó, ú, ñ, ü, ¿, ¡)
  - Normalizes whitespace

- **Translation Agent** (GPT-4o)
  - Two-step process: initial translation ’ refinement
  - Optimized for literary style and natural Russian phrasing
  - Returns only final refined output

### Concurrency & Resilience

- **Async/await** architecture with semaphore-controlled concurrency
- **Automatic retries**: 3 attempts with exponential backoff
- **Batch saves**: Periodic writes to prevent data loss
- **Failed item tracking**: Marked with `[TRANSLATION FAILED]` for selective retry

### Data Flow

```
markdown ’ paragraphs.json ’ subtitles.json ’ output.md
(Spanish)   (array of ES)     (array of {ES, RU})  (bilingual)
```

## File Formats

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

**output.md**: Alternating RU/ES paragraphs
```
Russian translation

Spanish original text

* * *

Next Russian translation

Next Spanish text

* * *
```

## Performance

- Default concurrency of 10 balances speed with API rate limits
- Batch saves every 10 items minimize data loss risk
- Retry logic handles transient API failures automatically

## Troubleshooting

**Failed Translations**: If some translations fail, use the `--retry-failed` flag to reprocess only those items without affecting successful translations.

**Rate Limits**: Reduce concurrency with `--concurrency 5` if hitting API rate limits.

**Memory Issues**: Process in smaller batches using `--limit` parameter.

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]
