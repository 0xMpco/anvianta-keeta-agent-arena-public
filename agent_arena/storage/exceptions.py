from __future__ import annotations


class StorageError(RuntimeError):
    pass


class StoragePathTraversalError(StorageError):
    pass
