"""Keep screen-reader output local. No link to a hosted translation dictionary."""

import sys
from pathlib import Path

(Path(sys.argv[1]) / "ann_words.h").write_text('#define ANN_WORDS_URL ""\n')
