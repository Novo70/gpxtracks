"""Keep the original Docker command working with older pilot images and scripts."""
from .osm_cli import main

if __name__=='__main__':
    main()
