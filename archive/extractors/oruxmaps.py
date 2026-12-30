def gpx_extra(root):
    """OruxMaps TEXTO blocks, including the start/end waypoints used by OruxMaps."""
    values = []
    for path in ('./{*}extensions', './{*}metadata/{*}extensions', './{*}trk/{*}extensions', './{*}wpt/{*}extensions'):
        for extensions in root.findall(path):
            for container in extensions.findall('{*}oruxmapsextensions'):
                # Only accept ext children in the container's own namespace.
                ns = container.tag.rpartition('}')[0] + '}' if '}' in container.tag else ''
                for node in container.findall(ns + 'ext'):
                    if node.get('type') == 'TEXTO':
                        value = ''.join(node.itertext()).strip()
                        if value:
                            values.append(value)
    return '\n\n'.join(values)
