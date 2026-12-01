"""Export readable language tables for native-speaker review (offline)."""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from utils.counting_numbers import LANGUAGES, canonical_words


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    hashes=[]
    for lang in sorted(LANGUAGES):
        data=''.join(f'{n}\t{word}\n' for n,word in enumerate(canonical_words(lang))).encode('utf-8')
        filename=f'{lang}.tsv'
        (args.output/filename).write_bytes(data)
        hashes.append(f'{hashlib.sha256(data).hexdigest()}  {filename}')
    (args.output/'SHA256SUMS').write_text('\n'.join(hashes)+'\n',encoding='utf-8')
    print(f'Exported {len(LANGUAGES)} canonical tables.')

if __name__=='__main__': main()
