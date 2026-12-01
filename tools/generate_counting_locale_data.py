"""Generate static ICU spellout data. Run with Python + ICU4C 76, not on the bot.
No ICU dependency is required at runtime. See generated module for license.
"""
import base64
import argparse
import hashlib
import ctypes as C
import ctypes.util
import pathlib
import zlib
from counting_extra_rules import RULES

LANGUAGES = 'zh ja ko vi th id ms fil my km hi ta en es fr de it pt nl ru uk pl el cs sk ro hu fi sv nb da bg ar fa he tr az kk sw af am eo ca et lv lt hr ne hy ka is sq ga cy lb mt fo ky be'.split()
LIMIT = 2000

def generate():
    lib=C.CDLL(ctypes.util.find_library('icui18n'))
    I=C.c_int32; U=C.c_uint16; P=C.c_void_p
    op=lib.unum_open_76; op.argtypes=[I,C.POINTER(U),I,C.c_char_p,P,C.POINTER(I)]; op.restype=P
    fmt=lib.unum_formatInt64_76; fmt.argtypes=[P,C.c_int64,C.POINTER(U),I,P,C.POINTER(I)]; fmt.restype=I
    loc=lib.unum_getLocaleByType_76; loc.argtypes=[P,I,C.POINTER(I)]; loc.restype=C.c_char_p
    close=lib.unum_close_76; close.argtypes=[P]
    for language in LANGUAGES:
        error=I(); handle=op(5,None,0,language.encode(),None,C.byref(error))
        if not handle or error.value>0: raise RuntimeError(language)
        try:
            if loc(handle,0,C.byref(error)).decode()!=language: raise RuntimeError('Locale fallback: '+language)
            words=[]
            for n in range(LIMIT+1):
                error=I(); buf=(U*512)(); length=fmt(handle,n,buf,len(buf),None,C.byref(error))
                if error.value>0 or not 0<length<len(buf): raise RuntimeError((language,n,error.value))
                word=bytes(buf)[:2*length].decode('utf-16-le')
                if any(c.isdecimal() for c in word) or '\n' in word: raise RuntimeError((language,n,word))
                words.append(word)
            if language=='be': words=[word.replace('i','і') for word in words]
            yield language,base64.b64encode(zlib.compress('\n'.join(words).encode(),9)).decode('ascii')
        finally: close(handle)
    for language,rule in RULES.items():
        words=[rule(n) for n in range(LIMIT+1)]
        if len(set(words))!=LIMIT+1: raise RuntimeError((language, "duplicate canonical word"))
        yield language,base64.b64encode(zlib.compress("\n".join(words).encode(),9)).decode("ascii")

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Compare regenerated tables without modifying files')
    args=parser.parse_args()
    target=pathlib.Path(__file__).resolve().parents[1]/'src/utils/counting_locale_data.py'
    if args.check:
        import runpy
        stored=runpy.run_path(str(target))['DATA']
        rebuilt=dict(generate())
        differences=sorted(k for k in set(stored)|set(rebuilt) if stored.get(k)!=rebuilt.get(k))
        if differences: raise SystemExit('Different generated tables: '+', '.join(differences))
        print('All generated tables match. SHA256:',hashlib.sha256(''.join(rebuilt[k] for k in sorted(rebuilt)).encode()).hexdigest())
        raise SystemExit(0)
    license='''UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright © 2016-2024 Unicode, Inc.

NOTICE TO USER: Carefully read the following legal agreement. BY
DOWNLOADING, INSTALLING, COPYING OR OTHERWISE USING DATA FILES, AND/OR
SOFTWARE, YOU UNEQUIVOCALLY ACCEPT, AND AGREE TO BE BOUND BY, ALL OF THE
TERMS AND CONDITIONS OF THIS AGREEMENT. IF YOU DO NOT AGREE, DO NOT
DOWNLOAD, INSTALL, COPY, DISTRIBUTE OR USE THE DATA FILES OR SOFTWARE.
Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.
THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.
IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.
Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.

SPDX-License-Identifier: Unicode-3.0'''
    with target.open('w',encoding='utf-8',newline='\n') as f:
        f.write('"""Offline ICU 76 and curated spellout output, one line per integer 0–2000.\nGenerated by tools/generate_counting_locale_data.py.\nSource: https://github.com/unicode-org/icu; additional rules in tools/counting_extra_rules.py. See docs/counting-indic-license.txt.\n\n'+license+'\n"""\n\nDATA = {\n')
        for lang,blob in generate():
            f.write(f'    {lang!r}: (\n')
            for i in range(0,len(blob),100): f.write('        '+repr(blob[i:i+100])+'\n')
            f.write('    ),\n')
        f.write('}\n')
