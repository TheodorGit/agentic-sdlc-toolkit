def to_csv(items):
    return ",".join(i["name"] for i in items)
