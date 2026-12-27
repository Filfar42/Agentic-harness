class LavoroNonEseguito(Exception):
    pass


class Esecutore:
    def __init__(self, operai):
        raise NotImplementedError
