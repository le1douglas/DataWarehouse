# a csv file's content as its header and its rows
# - imported as utils.ingestion.csv_file: the dags folder is on the python path
# - a parser for utils.ingestion.ingest_file
import io

import pandas as pd

from utils.ingestion.refused_at_ingest import RefusedAtIngest

# how pandas reads every file
# - utf-8-sig: a BOM at the start is stripped
# - doublequote: a quote inside a quoted value is written twice, "a ""quoted"" word"
# - no escape character: a backslash is an ordinary character
# - a space after the delimiter belongs to the value
_ENCODING = "utf-8-sig"
_DIALECT = {"delimiter": ",", "quotechar": '"', "doublequote": True, "escapechar": None, "skipinitialspace": False}


def parse(content: bytes) -> tuple[list[str], list[tuple[str, ...]]]:
    # a file pandas cannot parse is refused, nothing else is checked here
    # - every value stays the text the file holds: an empty field is '', staging makes it null
    # - header=None: the header is the first row, so a name given twice is not renamed
    # - a value with a line break is still one row
    try:
        table = pd.read_csv(
            io.BytesIO(content),
            encoding=_ENCODING,
            header=None,
            dtype=str,
            keep_default_na=False,
            na_filter=False,
            **_DIALECT,
        )
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise RefusedAtIngest(f"cannot be parsed: {error}") from error
    return table.iloc[0].tolist(), list(table.iloc[1:].itertuples(index=False, name=None))
