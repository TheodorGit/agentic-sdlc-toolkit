def search(items, q):
    return [i for i in items if q in i['name']]
