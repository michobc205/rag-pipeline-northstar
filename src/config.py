"""Settings chosen on the calibration set. Do not change them after the final run."""

CHUNK_SETTING = "paragraph"  # one chunk per policy paragraph (see reports/chunking_study_calibration.md)
EMBED_TITLE = True  # the document title is put in front of each chunk before embedding
TOP_K = 3  # how many chunks the retriever returns
MIN_SCORE = 0.47  # answer gate: the best chunk must score at least this (chosen on calibration)
