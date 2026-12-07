"""Shared in-memory scratch volume for adapter tests."""

from contextlib import contextmanager


class _Batch:
    def __init__(self, files):
        self.files = files

    def put_file(self, stream, path):
        self.files[path] = stream.getvalue()


class _Volume:
    def __init__(self):
        self.files = {}

    @contextmanager
    def batch_upload(self):
        yield _Batch(self.files)
