"""How the host of the tests, forge.example, is read: every fact holds, when its
adapter answers."""


def read_fact(url, fact, scope, token, matches):
    status, _ = access["request"]("GET", access["repository_path"](url),
                                  token[1])
    return status == 200, None


ADAPTER = {
    "read_fact": read_fact,
    "facts": lambda: ("Everything holds here.", {}),
}
