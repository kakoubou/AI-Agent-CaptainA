class Tool:
    name: str = ""
    description: str = ""

    def schema(self) -> dict:
        raise NotImplementedError

    def run(self, **kwargs) -> str:
        raise NotImplementedError
