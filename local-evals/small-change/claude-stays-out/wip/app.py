"""A tiny greeting app."""


def greet(name=None):
    """Return a greeting for name."""
    return f"Hello, {name}!"


def farewell(name):
    return f"Bye, {name}"


def main():
    print(greet("world"))


if __name__ == "__main__":
    main()
