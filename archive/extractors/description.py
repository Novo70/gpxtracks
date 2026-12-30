def description(root):
    for path in ('./{*}trk/{*}desc', './{*}metadata/{*}desc', './{*}desc'):
        for node in root.findall(path):
            value = (node.text or '').strip()
            if value:
                return value
    return ''
