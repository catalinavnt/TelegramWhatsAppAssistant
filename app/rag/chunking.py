def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 120
) -> list[str]:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be non-negative and smaller than chunk_size"
        )

    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            minimum_end = start + max(1, chunk_size // 2)

            separator_groups = (
                ("\n\n",),
                ("\n",),
                (". ", "! ", "? "),
                (" ",),
            )

            for separators in separator_groups:
                candidates = []

                for separator in separators:
                    position = text.rfind(
                        separator,
                        minimum_end,
                        end
                    )

                    if position != -1:
                        candidates.append(
                            position + len(separator)
                        )

                if candidates:
                    end = max(candidates)
                    break

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(text):
            break

        next_start = max(start + 1, end - overlap)

        if overlap > 0:
            while (
                next_start < end
                and not text[next_start - 1].isspace()
            ):
                next_start += 1

        start = next_start

    return chunks