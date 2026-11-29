"""Bounded, deterministic whole-number words; no translation or fuzzy matching."""
from functools import lru_cache
import re
import unicodedata

WORD_LIMIT = 999


def decimal_digits(text):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def bare(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '`':
        text = text[1:-1].strip()
    return text


def word_key(text):
    text = unicodedata.normalize('NFC', text).casefold()
    # Hyphenated number words and their space-separated equivalents.
    return ' '.join(text.replace('-', ' ').split())


EN = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
ES = 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve'.split()
FR = 'zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize'.split()
DE = 'null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn'.split()
AR = 'صفر واحد اثنان ثلاثة أربعة خمسة ستة سبعة ثمانية تسعة عشرة'.split()
HI = ('शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस '
      'बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस '
      'चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ '
      'साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी '
      'अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे').split()


def english(n):
    if n < 20: return EN[n]
    if n < 100:
        q,r = divmod(n,10)
        return ('twenty thirty forty fifty sixty seventy eighty ninety'.split()[q-2]
                + (' '+EN[r] if r else ''))
    q,r = divmod(n,100)
    return EN[q]+' hundred'+(' '+english(r) if r else '')


def spanish(n):
    if n < 30: return ES[n]
    if n < 100:
        q,r = divmod(n,10)
        return 'treinta cuarenta cincuenta sesenta setenta ochenta noventa'.split()[q-3]+(' y '+ES[r] if r else '')
    if n == 100: return 'cien'
    q,r = divmod(n,100)
    return 'ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos'.split()[q-1]+(' '+spanish(r) if r else '')


def french(n):
    if n < 17: return FR[n]
    if n < 20: return 'dix '+FR[n-10]
    if n < 70:
        q,r = divmod(n,10)
        return 'vingt trente quarante cinquante soixante'.split()[q-2]+(' et un' if r == 1 else ' '+FR[r] if r else '')
    if n < 80: return 'soixante '+('et onze' if n==71 else french(n-60))
    if n == 80: return 'quatre vingts'
    if n < 100: return 'quatre vingt '+french(n-80)
    q,r = divmod(n,100)
    return ('cent' if q==1 else FR[q]+' cent'+('s' if not r else ''))+(' '+french(r) if r else '')


def german(n):
    if n < 20: return DE[n]
    if n < 100:
        q,r = divmod(n,10)
        return (('ein' if r==1 else DE[r])+'und' if r else '')+'zwanzig dreißig vierzig fünfzig sechzig siebzig achtzig neunzig'.split()[q-2]
    q,r = divmod(n,100)
    return ('ein' if q==1 else DE[q])+'hundert'+(german(r) if r else '')


def arabic(n):
    if n <= 10: return AR[n]
    if n == 11: return 'أحد عشر'
    if n == 12: return 'اثنا عشر'
    if n < 20: return AR[n-10]+' عشر'
    if n < 100:
        q,r = divmod(n,10)
        unit = 'اثنان' if r==2 else AR[r]
        return (unit+' و' if r else '')+'عشرون ثلاثون أربعون خمسون ستون سبعون ثمانون تسعون'.split()[q-2]
    q,r = divmod(n,100)
    return 'مئة مئتان ثلاثمئة أربعمئة خمسمئة ستمئة سبعمئة ثمانمئة تسعمئة'.split()[q-1]+(' و'+arabic(r) if r else '')


def hindi(n):
    if n < 100: return HI[n]
    q,r = divmod(n,100)
    return HI[q]+' सौ'+(' '+HI[r] if r else '')


def cjk(n, japanese=False):
    digits='零一二三四五六七八九'
    if n < 10: return digits[n]
    q,r=divmod(n,100)
    if q:
        return ('' if japanese and q==1 else digits[q])+'百'+(('零' if not japanese and r<10 else '一' if not japanese and 10<=r<20 else '')+cjk(r,japanese) if r else '')
    q,r=divmod(n,10)
    return ('' if q==1 else digits[q])+'十'+(digits[r] if r else '')


@lru_cache(maxsize=1)
def word_numbers():
    values={}
    def add(word,n):
        key=word_key(word)
        if key in values and values[key]!=n:
            values[key]=None  # Never guess across conflicting language spellings.
        else: values[key]=n
    for n in range(WORD_LIMIT+1):
        en=english(n); es=spanish(n); ar=arabic(n)
        for word in (en,es,french(n),german(n),ar,hindi(n),cjk(n),cjk(n,True)):
            add(word,n)
        if n>=100 and n%100: add(en.replace(' hundred ',' hundred and '),n)
        # Common Spanish unaccented and Arabic hundred spelling variants.
        add(''.join(c for c in unicodedata.normalize('NFD',es) if not unicodedata.combining(c)),n)
        add(ar.replace('مئة','مائة').replace('مئتان','مائتان'),n)
    for word,n in [('〇',0),('ゼロ',0),('सात',7),('पांच',5),('छः',6),('नौ',9),('اثنين',2),('إثنان',2),('deux cents',200)]:
        add(word,n)
    return values


def parse_number_word(text):
    text=bare(text)
    if not text or len(text)>250 or (not text[0].isalpha() and text[0]!='〇'): return None
    if text.endswith('-') or re.search(r'\s-|-\s|--',text): return None
    return word_numbers().get(word_key(text))
