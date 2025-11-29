#!/usr/bin/env python3
"""
Split a markdown file into semantic chunks of approximately 600 characters each.
Uses spaCy for sentence segmentation to avoid splitting sentences in the middle.
"""

import json
import spacy
from pathlib import Path


def load_text(file_path: str) -> str:
    """Load text from markdown file."""
    return Path(file_path).read_text(encoding='utf-8')


def split_into_semantic_chunks(text: str, target_size: int = 600) -> list[str]:
    """
    Split text into semantic chunks of approximately target_size characters.
    Uses spaCy for sentence segmentation to avoid splitting sentences.

    Args:
        text: Input text to split
        target_size: Target size for each chunk in characters (default: 600)

    Returns:
        List of text chunks
    """
    # Load spaCy model with sentencizer for efficient sentence detection
    nlp = spacy.load("en_core_web_sm", exclude=["ner", "parser"])
    nlp.enable_pipe("senter")

    # Process the text to get sentence boundaries
    doc = nlp(text)

    chunks = []
    current_chunk = []
    current_size = 0

    for sent in doc.sents:
        sent_text = sent.text.strip()
        sent_len = len(sent_text)

        # Skip empty sentences
        if not sent_text:
            continue

        # If adding this sentence would exceed target size significantly
        # and we already have content, start a new chunk
        if current_size > 0 and current_size + sent_len > target_size * 1.5:
            # Join current chunk and add to list
            chunk_text = ' '.join(current_chunk)
            if chunk_text:
                chunks.append(chunk_text)

            # Start new chunk with current sentence
            current_chunk = [sent_text]
            current_size = sent_len
        else:
            # Add sentence to current chunk
            current_chunk.append(sent_text)
            current_size += sent_len + 1  # +1 for space

            # If we've reached approximately the target size, finalize chunk
            if current_size >= target_size:
                chunk_text = ' '.join(current_chunk)
                if chunk_text:
                    chunks.append(chunk_text)
                current_chunk = []
                current_size = 0

    # Add any remaining content as final chunk
    if current_chunk:
        chunk_text = ' '.join(current_chunk)
        if chunk_text:
            chunks.append(chunk_text)

    return chunks


def save_chunks_to_json(chunks: list[str], output_path: str):
    """Save chunks to JSON file as array."""
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)


def main():
    """Main function to process the file."""
    input_file = "48_laws_of_power_-_Robert_Greene.md"
    output_file = "paragraphs_48.json"
    target_chunk_size = 600

    print(f"Loading text from {input_file}...")
    text = load_text(input_file)

    print(f"Splitting into semantic chunks (target: {target_chunk_size} characters)...")
    chunks = split_into_semantic_chunks(text, target_chunk_size)

    print(f"Created {len(chunks)} chunks")
    print(f"Average chunk size: {sum(len(c) for c in chunks) / len(chunks):.0f} characters")

    # Show statistics
    min_size = min(len(c) for c in chunks)
    max_size = max(len(c) for c in chunks)
    print(f"Chunk size range: {min_size} - {max_size} characters")

    print(f"Saving to {output_file}...")
    save_chunks_to_json(chunks, output_file)

    print("Done!")

    # Show first 3 chunks as examples
    print("\nFirst 3 chunks as examples:")
    for i, chunk in enumerate(chunks[:3], 1):
        print(f"\n--- Chunk {i} ({len(chunk)} chars) ---")
        print(chunk[:200] + "..." if len(chunk) > 200 else chunk)


if __name__ == "__main__":
    main()
