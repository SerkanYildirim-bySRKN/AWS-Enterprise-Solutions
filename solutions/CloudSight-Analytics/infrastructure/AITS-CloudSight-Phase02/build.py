"""Build a dependency-free CloudFormation template from the reviewable sources."""
from pathlib import Path
import textwrap
from src.processor import COLUMNS

ROOT=Path(__file__).resolve().parent

def render():
    base=(ROOT/'src/stack.base.yaml').read_text(encoding='utf-8')
    code=(ROOT/'src/processor.py').read_text(encoding='utf-8').rstrip()
    schema='\n'.join('            - {Name: '+k+', Type: '+v+'}' for k,v in COLUMNS.items())
    out=base.replace('@@COLUMNS@@',schema).replace('@@PROCESSOR@@',textwrap.indent(code,' '*10))
    if '@@' in out or len(out.encode())>51200:
        raise ValueError('template packaging failed')
    return out

if __name__=='__main__':
    (ROOT/'cloudsight.yaml').write_bytes(render().encode())
