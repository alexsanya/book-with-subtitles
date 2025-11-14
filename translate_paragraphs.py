#!/usr/bin/env python3
"""
Translate Spanish paragraphs to Russian using PydanticAI and OpenAI.

Reads paragraphs from paragraphs.json, processes each through:
1. Cleaning agent: removes special characters and fixes spelling
2. Translation agent: translates to Russian with refinement step

Output is saved to subtitles.json as an array of objects with ES and RU fields.
"""

import argparse
import json
import os
import time
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from tqdm import tqdm


# ============================================================================
# Pydantic Models
# ============================================================================

class CleanedText(BaseModel):
    """Model for cleaned Spanish text."""
    text: str = Field(description="Cleaned Spanish text with special characters removed and spelling fixed")


class TranslationResult(BaseModel):
    """Model for Russian translation."""
    translation: str = Field(description="Refined Russian translation of the Spanish text")


class SubtitleItem(BaseModel):
    """Model for final subtitle output with Spanish and Russian text."""
    ES: str = Field(description="Cleaned Spanish text")
    RU: str = Field(description="Russian translation")


# ============================================================================
# PydanticAI Agents
# ============================================================================

# Agent for cleaning Spanish text
cleaning_agent = Agent(
    'openai:gpt-4o',
    output_type=CleanedText,
    system_prompt=(
        "You are a text cleaning specialist for Spanish language texts. "
        "Your task is to:\n"
        "1. Remove or fix special characters and encoding errors (like 'Ø', 'œ', 'Æ', etc.)\n"
        "2. Fix spelling errors while preserving the original meaning\n"
        "3. Preserve proper Spanish characters (á, é, í, ó, ú, ñ, ü, ¿, ¡)\n"
        "4. Normalize whitespace and line breaks\n"
        "5. Keep the text natural and readable in Spanish\n"
        "Return only the cleaned text without any explanations."
    )
)

# Agent for translating to Russian
translation_agent = Agent(
    'openai:gpt-4o',
    output_type=TranslationResult,
    system_prompt=(
        "You are a professional Spanish to Russian translator specializing in literary texts. "
        "Translate the provided Spanish text to Russian following these steps:\n"
        "1. First, create an accurate initial translation from Spanish to Russian\n"
        "2. Then, refine the Russian translation to ensure:\n"
        "   - Natural Russian phrasing and word order\n"
        "   - Appropriate literary style and tone\n"
        "   - Correct grammar and spelling\n"
        "   - Cultural appropriateness\n"
        "Return only the final refined Russian translation without explanations or the intermediate steps."
    )
)


# ============================================================================
# Processing Functions
# ============================================================================

def process_paragraph(text: str, max_retries: int = 3) -> Optional[SubtitleItem]:
    """
    Process a single paragraph: clean and translate.

    Args:
        text: Raw Spanish text to process
        max_retries: Maximum number of retry attempts for API calls

    Returns:
        SubtitleItem with cleaned Spanish and Russian translation, or None if failed
    """
    # Retry logic with exponential backoff
    for attempt in range(max_retries):
        try:
            # Step 1: Clean the Spanish text
            clean_result = cleaning_agent.run_sync(text)
            cleaned_spanish = clean_result.output.text

            # Step 2: Translate to Russian
            translation_result = translation_agent.run_sync(cleaned_spanish)
            russian_text = translation_result.output.translation

            # Create final subtitle item
            return SubtitleItem(ES=cleaned_spanish, RU=russian_text)

        except Exception as e:
            if attempt < max_retries - 1:
                # Exponential backoff: wait 2^attempt seconds
                wait_time = 2 ** attempt
                time.sleep(wait_time)
            else:
                # Final attempt failed
                print(f"\nError processing paragraph after {max_retries} attempts: {e}")
                return None

    return None


def save_subtitles(subtitles: list[SubtitleItem], output_file: Path) -> None:
    """
    Save subtitles to JSON file.

    Args:
        subtitles: List of SubtitleItem objects
        output_file: Path to output JSON file
    """
    # Convert Pydantic models to dicts
    data = [item.model_dump() for item in subtitles]

    with output_file.open('w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    """Main processing function."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Translate Spanish paragraphs to Russian using PydanticAI and OpenAI"
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=None,
        help='Maximum number of paragraphs to process (default: process all)'
    )
    parser.add_argument(
        '--input',
        type=str,
        default='paragraphs.json',
        help='Input JSON file with Spanish paragraphs (default: paragraphs.json)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='subtitles.json',
        help='Output JSON file for subtitles (default: subtitles.json)'
    )
    parser.add_argument(
        '--batch-size',
        type=int,
        default=10,
        help='Save progress every N items (default: 10)'
    )

    args = parser.parse_args()

    # Check for OpenAI API key
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: OPENAI_API_KEY environment variable not set")
        print("Please set it with: export OPENAI_API_KEY='your-api-key'")
        return 1

    # Load input paragraphs
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: Input file not found: {args.input}")
        return 1

    with input_path.open('r', encoding='utf-8') as f:
        paragraphs = json.load(f)

    # Apply limit if specified
    total_paragraphs = len(paragraphs)
    if args.limit:
        paragraphs = paragraphs[:args.limit]
        print(f"Processing {len(paragraphs)} of {total_paragraphs} paragraphs (limit applied)")
    else:
        print(f"Processing all {total_paragraphs} paragraphs")

    # Process paragraphs with progress bar
    subtitles = []
    failed_count = 0
    output_path = Path(args.output)

    with tqdm(total=len(paragraphs), desc="Translating", unit="paragraph") as pbar:
        for i, paragraph in enumerate(paragraphs):
            # Process the paragraph
            result = process_paragraph(paragraph)

            if result:
                subtitles.append(result)
            else:
                failed_count += 1
                # Add placeholder for failed items to maintain indexing
                subtitles.append(SubtitleItem(
                    ES=paragraph,
                    RU="[TRANSLATION FAILED]"
                ))

            # Save progress in batches
            if (i + 1) % args.batch_size == 0 or (i + 1) == len(paragraphs):
                save_subtitles(subtitles, output_path)

            # Update progress bar
            pbar.update(1)

    # Final save
    save_subtitles(subtitles, output_path)

    # Print summary
    print(f"\n{'='*60}")
    print(f"Processing complete!")
    print(f"Total processed: {len(paragraphs)}")
    print(f"Successful: {len(paragraphs) - failed_count}")
    print(f"Failed: {failed_count}")
    print(f"Output saved to: {output_path}")
    print(f"{'='*60}")

    return 0


if __name__ == "__main__":
    exit(main())
