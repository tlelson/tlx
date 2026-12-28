import csv
from io import BytesIO

import pytest
from botocore.response import StreamingBody

from tlx.util import s3_text_stream


def test_csv_across_short_reads():
    class ShortReads(BytesIO):
        def read(self, size=-1):
            assert size > 0  # Never request the whole object.
            return super().read(min(size, 2))

    data = 'name,note\r\n雪,"a, b\r\nnext line"\r\nlast,row'.encode('utf-8')
    raw = ShortReads(data)
    with s3_text_stream(StreamingBody(raw, len(data))) as text:
        assert raw.tell() == 0
        rows = csv.reader(text)
        assert next(rows) == ['name', 'note']
        assert raw.tell() < len(data)
        assert list(rows) == [['雪', 'a, b\r\nnext line'], ['last', 'row']]
    assert raw.closed


def test_explicit_encoding():
    data = b'caf\xe9,1\n'
    with s3_text_stream(StreamingBody(BytesIO(data), len(data)), encoding='latin-1') as text:
        assert list(csv.reader(text)) == [['café', '1']]


def test_empty_body():
    with s3_text_stream(StreamingBody(BytesIO(), 0)) as text:
        assert list(csv.reader(text)) == []


def test_decode_error_closes_body():
    raw = BytesIO(b'\xff')
    with pytest.raises(UnicodeDecodeError):
        with s3_text_stream(StreamingBody(raw, 1)) as text:
            next(text)
    assert raw.closed
