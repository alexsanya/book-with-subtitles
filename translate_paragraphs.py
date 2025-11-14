#!/usr/bin/env python3
"""
Translate Spanish paragraphs to Russian using PydanticAI and OpenAI with concurrent processing.

Reads paragraphs from paragraphs.json, processes each through:
1. Cleaning agent: removes special characters and fixes spelling
2. Translation agent: translates to Russian with refinement step

Uses async/await with semaphore-controlled concurrency for parallel API calls.
Output is saved to subtitles.json as an array of objects with ES and RU fields.
"""

import argparse
import asyncio
import json
import os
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
# Shared State for Concurrent Processing
# ============================================================================

class ProcessingState:
    """Thread-safe state for tracking concurrent processing."""

    def __init__(self):
        self.success_count = 0
        self.failed_count = 0
        self.lock = asyncio.Lock()

    async def increment_success(self):
        async with self.lock:
            self.success_count += 1

    async def increment_failed(self):
        async with self.lock:
            self.failed_count += 1

    async def get_counts(self):
        async with self.lock:
            return self.success_count, self.failed_count


# ============================================================================
# Processing Functions
# ============================================================================

async def process_paragraph_async(
    text: str,
    semaphore: asyncio.Semaphore,
    state: ProcessingState,
    max_retries: int = 3
) -> Optional[SubtitleItem]:
    """
    Process a single paragraph asynchronously: clean and translate.

    Args:
        text: Raw Spanish text to process
        semaphore: Semaphore to limit concurrent requests
        state: Shared processing state for tracking
        max_retries: Maximum number of retry attempts for API calls

    Returns:
        SubtitleItem with cleaned Spanish and Russian translation, or None if failed
    """
    async with semaphore:  # Limit concurrent API calls
        # Retry logic with exponential backoff
        for attempt in range(max_retries):
            try:
                # Step 1: Clean the Spanish text
                clean_result = await cleaning_agent.run(text)
                cleaned_spanish = clean_result.output.text

                # Step 2: Translate to Russian
                translation_result = await translation_agent.run(cleaned_spanish)
                russian_text = translation_result.output.translation

                # Create final subtitle item
                await state.increment_success()
                return SubtitleItem(ES=cleaned_spanish, RU=russian_text)

            except Exception as e:
                if attempt < max_retries - 1:
                    # Exponential backoff: wait 2^attempt seconds
                    wait_time = 2 ** attempt
                    await asyncio.sleep(wait_time)
                else:
                    # Final attempt failed
                    await state.increment_failed()
                    return None

    return None


async def save_subtitles_async(
    subtitles: list[SubtitleItem],
    output_file: Path,
    lock: asyncio.Lock
) -> None:
    """
    Save subtitles to JSON file with async lock protection.

    Args:
        subtitles: List of SubtitleItem objects
        output_file: Path to output JSON file
        lock: Lock to prevent concurrent writes
    """
    async with lock:
        # Convert Pydantic models to dicts
        data = [item.model_dump() for item in subtitles]

        # Write to file synchronously (file I/O is fast enough)
        with output_file.open('w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


async def process_all_paragraphs(
    paragraphs: list[str],
    concurrency: int,
    batch_size: int,
    output_path: Path
) -> tuple[list[SubtitleItem], int]:
    """
    Process all paragraphs with concurrent execution.

    Args:
        paragraphs: List of paragraphs to process
        concurrency: Maximum number of concurrent API requests
        batch_size: Save progress every N items
        output_path: Path to output file

    Returns:
        Tuple of (subtitles list, failed count)
    """
    semaphore = asyncio.Semaphore(concurrency)
    state = ProcessingState()
    save_lock = asyncio.Lock()

    # Storage for results (preserving order)
    results: list[Optional[SubtitleItem]] = [None] * len(paragraphs)
    subtitles: list[SubtitleItem] = []

    # Progress bar with custom format
    pbar = tqdm(
        total=len(paragraphs),
        desc="Translating",
        unit="paragraph",
        bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]'
    )

    async def process_with_index(idx: int, text: str):
        """Process a paragraph and store result at correct index."""
        result = await process_paragraph_async(text, semaphore, state, max_retries=3)
        results[idx] = result

        # Update progress bar with current stats
        success, failed = await state.get_counts()
        pbar.set_postfix_str(f"✓ {success} | ✗ {failed}", refresh=False)
        pbar.update(1)

        # Save in batches
        if (idx + 1) % batch_size == 0:
            # Collect all completed results so far
            current_subtitles = []
            for r in results[:idx + 1]:
                if r is not None:
                    current_subtitles.append(r)
                else:
                    # Placeholder for failed items
                    current_subtitles.append(SubtitleItem(
                        ES=paragraphs[results.index(r)] if r in results else "",
                        RU="[TRANSLATION FAILED]"
                    ))
            await save_subtitles_async(current_subtitles, output_path, save_lock)

    # Process all paragraphs concurrently
    tasks = [
        process_with_index(idx, text)
        for idx, text in enumerate(paragraphs)
    ]

    await asyncio.gather(*tasks)
    pbar.close()

    # Build final subtitles list
    for idx, result in enumerate(results):
        if result is not None:
            subtitles.append(result)
        else:
            # Add placeholder for failed items
            subtitles.append(SubtitleItem(
                ES=paragraphs[idx],
                RU="[TRANSLATION FAILED]"
            ))

    final_success, final_failed = await state.get_counts()
    return subtitles, final_failed


async def main_async():
    """Main async processing function."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Translate Spanish paragraphs to Russian using PydanticAI and OpenAI (with concurrency)"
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
    parser.add_argument(
        '--concurrency',
        type=int,
        default=10,
        help='Maximum number of concurrent API requests (default: 10)'
    )
    parser.add_argument(
        '--retry-failed',
        action='store_true',
        help='Retry only failed translations from existing subtitles.json (marked with [TRANSLATION FAILED])'
    )

    args = parser.parse_args()

    # Check for OpenAI API key
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: OPENAI_API_KEY environment variable not set")
        print("Please set it with: export OPENAI_API_KEY='your-api-key'")
        return 1

    # Handle retry-failed mode
    if args.retry_failed:
        output_path = Path(args.output)
        if not output_path.exists():
            print(f"Error: Cannot retry failed translations - output file not found: {args.output}")
            print("Run without --retry-failed first to create the initial subtitles.json file")
            return 1

        # Load existing subtitles
        with output_path.open('r', encoding='utf-8') as f:
            existing_subtitles = json.load(f)

        # Find failed items (marked with [TRANSLATION FAILED])
        failed_indices = []
        failed_texts = []
        for idx, item in enumerate(existing_subtitles):
            if item.get('RU') == '[TRANSLATION FAILED]':
                failed_indices.append(idx)
                failed_texts.append(item.get('ES', ''))

        if not failed_indices:
            print("No failed translations found in subtitles.json")
            print("All translations completed successfully!")
            return 0

        print(f"Found {len(failed_indices)} failed translations to retry")
        print(f"Failed item indices: {failed_indices[:10]}{'...' if len(failed_indices) > 10 else ''}")

        # Process only failed items
        print(f"Concurrency level: {args.concurrency} simultaneous requests\n")

        # Process failed paragraphs
        semaphore = asyncio.Semaphore(args.concurrency)
        state = ProcessingState()

        # Progress bar
        pbar = tqdm(
            total=len(failed_texts),
            desc="Retrying failed",
            unit="paragraph",
            bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]'
        )

        async def retry_single(text: str) -> Optional[SubtitleItem]:
            result = await process_paragraph_async(text, semaphore, state, max_retries=3)
            success, failed = await state.get_counts()
            pbar.set_postfix_str(f"✓ {success} | ✗ {failed}", refresh=False)
            pbar.update(1)
            return result

        # Process all failed items concurrently
        tasks = [retry_single(text) for text in failed_texts]
        retry_results = await asyncio.gather(*tasks)
        pbar.close()

        # Update existing subtitles with retry results
        for orig_idx, retry_result in zip(failed_indices, retry_results):
            if retry_result is not None:
                existing_subtitles[orig_idx] = retry_result.model_dump()
            # If still failed, leave the [TRANSLATION FAILED] marker

        # Save updated subtitles
        with output_path.open('w', encoding='utf-8') as f:
            json.dump(existing_subtitles, f, ensure_ascii=False, indent=2)

        # Print summary
        final_success, final_failed = await state.get_counts()
        print(f"\n{'='*60}")
        print(f"Retry complete!")
        print(f"Total retried: {len(failed_indices)}")
        print(f"Successful: {final_success}")
        print(f"Still failed: {final_failed}")
        print(f"Updated output saved to: {output_path}")
        print(f"{'='*60}")

        return 0

    # Normal mode: Load input paragraphs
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

    print(f"Concurrency level: {args.concurrency} simultaneous requests")
    print(f"Batch save interval: every {args.batch_size} items\n")

    # Process paragraphs concurrently
    output_path = Path(args.output)
    subtitles, failed_count = await process_all_paragraphs(
        paragraphs,
        args.concurrency,
        args.batch_size,
        output_path
    )

    # Final save
    async with asyncio.Lock():
        save_lock = asyncio.Lock()
        await save_subtitles_async(subtitles, output_path, save_lock)

    # Print summary
    print(f"\n{'='*60}")
    print(f"Processing complete!")
    print(f"Total processed: {len(paragraphs)}")
    print(f"Successful: {len(paragraphs) - failed_count}")
    print(f"Failed: {failed_count}")
    print(f"Output saved to: {output_path}")
    print(f"{'='*60}")

    return 0


def main():
    """Synchronous entry point that runs async main."""
    return asyncio.run(main_async())


if __name__ == "__main__":
    exit(main())
