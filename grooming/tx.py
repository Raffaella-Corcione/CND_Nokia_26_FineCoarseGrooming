"""Blocco e log di annullamento (rollback) delle modifiche di stato."""


class Blocked(Exception):
    def __init__(self, reason):
        self.reason = reason


class Tx:
    """Log di annullamento: ogni modifica di stato passa di qui, cosi' si puo' fare rollback."""

    def __init__(self):
        self.log = []

    def mark(self):
        return len(self.log)

    def add(self, obj, attr, delta, limit=None, reason=None):
        old = getattr(obj, attr)
        setattr(obj, attr, old + delta)
        self.log.append(lambda: setattr(obj, attr, old))
        if limit is not None and old + delta > limit:
            raise Blocked(reason)

    def do(self, undo):
        self.log.append(undo)

    def rollback(self, mark=0):
        while len(self.log) > mark:
            self.log.pop()()

    def commit(self):
        self.log.clear()

