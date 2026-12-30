from typing import List, Dict
from pathlib import Path
import json
import re

class TextChunker:
    def __init__(self, chunk_size: int = 300, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_text(self, text: str, metadata: Dict = None) -> List[Dict]:
        if self.overlap >= self.chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")

        chunks = []
        start = 0
        chunk_id = 1

        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            chunk_content = text[start:end]

            chunk_metadata = {"chunk_id": chunk_id, "start_char": start, "end_char": end}
            if metadata:
                chunk_metadata.update(metadata)

            chunks.append({
                "text": chunk_content,
                "metadata": chunk_metadata
            })

            if end == len(text):
                break

            start = end - self.overlap
            chunk_id += 1

        return chunks

    def save_chunks(self, chunks: List[Dict], output_dir: Path, base_filename: str):
        """Save chunks to individual text files."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        for chunk in chunks:
            chunk_id = chunk['metadata']['chunk_id']
            filename = f"{base_filename}_chunk_{chunk_id}.txt"
            filepath = output_dir / filename
            
            content = f"Chunk ID: {chunk_id}\nMetadata: {json.dumps(chunk['metadata'])}\n\nText:\n{chunk['text']}"
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)

    def load_chunks(self, input_dir: Path, pattern: str) -> List[Dict]:
        """Load chunks from text files."""
        chunks = []
        
        for filepath in input_dir.glob(pattern):
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse the content
            lines = content.split('\n')
            text_start = None
            metadata = {}
            
            for i, line in enumerate(lines):
                if line == 'Text:':
                    text_start = i + 1
                    break
                elif line.startswith('Metadata:'):
                    metadata_str = line[9:].strip()
                    try:
                        metadata = json.loads(metadata_str)
                    except:
                        pass
            
            if text_start is not None:
                text = '\n'.join(lines[text_start:])
                chunks.append({
                    'text': text,
                    'metadata': metadata
                })
        
        return chunks


def chunk_text(
    text: str,
    chunk_size: int = 300,
    overlap: int = 50,
    metadata: Dict = None,
) -> List[Dict]:
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    def is_heading(line: str) -> bool:
        normalized = " ".join(line.split())
        if not normalized or len(normalized) > 100 or len(normalized.split()) > 12:
            return False
        if normalized.isupper() and re.search(r"[A-Z]", normalized):
            return True
        return (
            normalized.istitle()
            and normalized.lower().endswith(
                (" diseases", " conditions", " disorders", " section")
            )
        )

    def split_sentences(paragraph: str) -> list[str]:
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\u2022])", paragraph.strip())
        sentences = []
        abbreviations = re.compile(
            r"(?:\b(?:dr|tab|inj|cap|no|vs|etc|mg|ml|e\.g|i\.e)\.)$",
            re.IGNORECASE,
        )
        for part in parts:
            if sentences and abbreviations.search(sentences[-1].rstrip()):
                sentences[-1] += " " + part
            else:
                sentences.append(part)
        return [sentence for sentence in sentences if sentence.strip()]

    section_units = []
    current_section = "General guideline"
    paragraph_lines = []

    def flush_paragraph():
        nonlocal paragraph_lines
        if not paragraph_lines:
            return
        paragraph = " ".join(" ".join(paragraph_lines).split())
        section_units.append((current_section, paragraph))
        paragraph_lines = []

    for line in text.splitlines():
        line = line.strip()
        if not line:
            flush_paragraph()
        elif is_heading(line):
            flush_paragraph()
            current_section = " ".join(line.split())
        else:
            paragraph_lines.append(line)
    flush_paragraph()

    units = []
    source_word_index = 0
    for section, paragraph in section_units:
        for sentence in split_sentences(paragraph):
            words = sentence.split()
            if len(words) > chunk_size:
                for part_start in range(0, len(words), chunk_size):
                    part = words[part_start:part_start + chunk_size]
                    units.append((
                        section,
                        " ".join(part),
                        source_word_index + part_start,
                        source_word_index + part_start + len(part),
                    ))
            else:
                units.append((
                    section,
                    sentence,
                    source_word_index,
                    source_word_index + len(words),
                ))
            source_word_index += len(words)

    chunks = []
    current_units = []
    current_word_count = 0

    def emit_chunk():
        nonlocal current_units, current_word_count
        if not current_units:
            return
        chunk_id = len(chunks) + 1
        chunk = {
            "chunk_id": chunk_id,
            "start_word": current_units[0][2],
            "end_word": current_units[-1][3],
            "section": current_units[0][0],
            "text": " ".join(unit[1] for unit in current_units),
        }
        chunks.append(chunk)

        overlap_units = []
        overlap_word_count = 0
        for unit in reversed(current_units):
            unit_size = len(unit[1].split())
            if overlap_word_count + unit_size > overlap:
                break
            overlap_units.insert(0, unit)
            overlap_word_count += unit_size
        current_units = overlap_units
        current_word_count = overlap_word_count

    for unit in units:
        unit_size = len(unit[1].split())
        if current_units and unit[0] != current_units[-1][0]:
            emit_chunk()
            current_units = []
            current_word_count = 0
        elif current_units and current_word_count + unit_size > chunk_size:
            emit_chunk()
            while current_units and current_word_count + unit_size > chunk_size:
                removed = current_units.pop(0)
                current_word_count -= len(removed[1].split())
        current_units.append(unit)
        current_word_count += unit_size
    emit_chunk()

    if metadata:
        for chunk in chunks:
            chunk.update(metadata)
    return chunks