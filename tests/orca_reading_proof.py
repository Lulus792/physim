"""Validate completed Orca contexts against the native document, never end offset alone."""
import re


def speech_text(text):
    # Orca's speech cleanup removes whitespace before punctuation. Preserve
    # spaces between words, punctuation itself and all other characters.
    return re.sub(r'\s+([.,;:!?])', r'\1', ' '.join(text.split()))


def completed_document_proof(debug, native_text, title):
    pattern = (r"SAY ALL PROGRESS CALLBACK: Completed SAY ALL: \[document text: '"
               + re.escape(title)
               + r"' \(0x[0-9a-fA-F]+\)\]\s+'(.*?)' \((\d+)-(\d+), current: (\d+)\)")
    covered = bytearray(len(native_text))
    matched, rejected = [], []
    for record in re.finditer(pattern, debug, re.S):
        text, begin, end, current = record.groups()
        begin, end, current = map(int, (begin, end, current))
        if (0 <= begin < end <= len(native_text) and current == end
                and speech_text(text) == speech_text(native_text[begin:end])):
            covered[begin:end] = b'\x01' * (end-begin)
            matched.append([begin, end])
        else:
            rejected.append(dict(begin=begin, end=end, current=current, text=text[:160]))
    missing = [i for i, char in enumerate(native_text) if not char.isspace() and not covered[i]]
    required = sum(not char.isspace() for char in native_text)
    return dict(complete=bool(required and matched and not missing),
                native_characters=len(native_text), required_characters=required,
                completed_characters=required-len(missing),
                completed_contexts=len(matched), completed_ranges=matched,
                maximum_end=max((end for _, end in matched), default=0),
                missing_characters=len(missing), first_missing_offsets=missing[:20],
                rejected_contexts=len(rejected), rejected_examples=rejected[:8])
