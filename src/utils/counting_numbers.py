"""Bounded, deterministic whole-number words; no translation or fuzzy matching."""
from functools import lru_cache
import re
import base64
import zlib
import unicodedata

WORD_LIMIT = 2000


def decimal_digits(text):
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def bare(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '`':
        text = text[1:-1].strip()
    return text


def word_key(text):
    text = unicodedata.normalize('NFC', text).casefold().translate({0xad:None, 0x200b:None, 0x200c:None, 0x200d:None, 0x2019:39})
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


# Canonical offline spellout data, plus curated variants. No network or ICU at runtime.
from utils.counting_locale_data import DATA

LANGUAGES = dict(zip(
    'zh ja ko vi th id ms fil my km hi ta en es fr de it pt nl ru uk pl el cs sk ro hu fi sv nb da bg ar fa he tr az kk sw af am eo ca et lv lt hr ne hy mr'.split(),
    ('Chinese|Japanese|Korean|Vietnamese|Thai|Indonesian|Malay|Filipino|Burmese|Khmer|Hindi|Tamil|English|Spanish|French|German|Italian|Portuguese|Dutch|Russian|Ukrainian|Polish|Greek|Czech|Slovak|Romanian|Hungarian|Finnish|Swedish|Norwegian|Danish|Bulgarian|Arabic|Persian|Hebrew|Turkish|Azerbaijani|Kazakh|Swahili|Afrikaans|Amharic|Esperanto|Catalan|Estonian|Latvian|Lithuanian|Croatian|Nepali|Armenian|Marathi').split('|')))

LANGUAGES.update(dict(zip(
    'ur bn pa gu te kn ml ka is sr bs sl sq mk ga cy lb mt fo ky be uz mn gl eu'.split(),
    'Urdu|Bengali|Punjabi|Gujarati|Telugu|Kannada|Malayalam|Georgian|Icelandic|Serbian|Bosnian|Slovenian|Albanian|Macedonian|Irish|Welsh|Luxembourgish|Maltese|Faroese|Kyrgyz|Belarusian|Uzbek|Mongolian|Galician|Basque'.split('|'))))

# Reuse small integer objects across languages, instead of storing one per key.
_WORD_VALUES=tuple(range(WORD_LIMIT+1))
_WORD_TRANSLATION={0xad:None,0x200b:None,0x200c:None,0x200d:None,0x2019:39,0x02bc:39,0x02bb:39, **{c:None for c in range(0x64b,0x653)},0x670:None}
SERBIAN_CYRILLIC=dict(zip('abvgdezijklmnoprstufhcčćšđž', 'абвгдезијклмнопрстуфхцчћшђж'))

def serbian_cyrillic(word):
    return ''.join(SERBIAN_CYRILLIC.get(c,c) for c in word.replace('dž','џ').replace('lj','љ').replace('nj','њ'))

MR = ('शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस '
      'वीस एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस एकतीस बत्तीस तेहतीस चौतीस पस्तीस छत्तीस सदतीस अडतीस एकोणचाळीस '
      'चाळीस एकचाळीस बेचाळीस त्रेचाळीस चव्वेचाळीस पंचेचाळीस सेहेचाळीस सत्तेचाळीस अठ्ठेचाळीस एकोणपन्नास पन्नास एकावन्न बावन्न त्रेपन्न चौपन्न पंचावन्न छप्पन्न सत्तावन्न अठ्ठावन्न एकोणसाठ '
      'साठ एकसष्ट बासष्ट त्रेसष्ट चौसष्ट पासष्ट सहासष्ट सदुसष्ट अडुसष्ट एकोणसत्तर सत्तर एकाहत्तर बाहत्तर त्र्याहत्तर चौऱ्याहत्तर पंच्याहत्तर शहात्तर सत्याहत्तर अठ्ठ्याहत्तर एकोणऐंशी '
      'ऐंशी एक्याऐंशी ब्याऐंशी त्र्याऐंशी चौऱ्याऐंशी पंच्याऐंशी शहाऐंशी सत्त्याऐंशी अठ्ठ्याऐंशी एकोणनव्वद नव्वद एक्याण्णव ब्याण्णव त्र्याण्णव चौऱ्याण्णव पंच्याण्णव शहाण्णव सत्त्याण्णव अठ्ठ्याण्णव नव्याण्णव').split()

# Conventional learner spellings, not fuzzy transliteration.
HI_LATIN = ('shunya ek do teen char paanch chhah saat aath nau das gyarah barah terah chaudah pandrah solah satrah atharah unnis '
            'bees ikkees baees teis chaubees pachchees chhabbees sattais atthais untees tees iktees battees taintees chauntees paintees chhattees saintees adtees untalees '
            'chalees iktalees bayalees taintalees chawalees paintalees chhiyalees saintalees adtalees unchaas pachaas ikyavan bavan tirpan chauvan pachpan chhappan sattavan atthavan unsath '
            'saath iksath baasath tirsath chaunsath painsath chhiyasath sadsath adsath unhattar sattar ikhattar bahattar tihattar chauhattar pachhattar chhihattar satahattar athhattar unasi '
            'assi ikyasi bayasi tirasi chaurasi pachasi chhiyasi sattasi atthasi navasi nabbe ikyanve banve tiranve chauranve pachanve chhiyanve sattanve atthanve ninyanve').split()


def south_asian(n, units, hundred, thousand, single_hundred=None):
    if n < 100: return units[n]
    if n >= 1000:
        q,r=divmod(n,1000)
        return units[q]+' '+thousand+(' '+south_asian(r,units,hundred,thousand,single_hundred) if r else '')
    q,r=divmod(n,100)
    return (single_hundred if q==1 and single_hundred else units[q]+' '+hundred)+(' '+units[r] if r else '')


def japanese_reading(n, latin=False):
    digits=('zero ichi ni san yon go roku nana hachi kyuu' if latin else 'ゼロ いち に さん よん ご ろく なな はち きゅう').split()
    if n<10: return digits[n]
    if n>=1000:
        q,r=divmod(n,1000); prefix=({1:'sen',2:'nisen'} if latin else {1:'せん',2:'にせん'})[q]
    elif n>=100:
        q,r=divmod(n,100)
        special=({1:'hyaku',3:'sanbyaku',6:'roppyaku',8:'happyaku'} if latin else {1:'ひゃく',3:'さんびゃく',6:'ろっぴゃく',8:'はっぴゃく'})
        prefix=special.get(q,digits[q]+('hyaku' if latin else 'ひゃく'))
    else:
        q,r=divmod(n,10); prefix=('' if q==1 else digits[q])+('juu' if latin else 'じゅう')
    return prefix+(japanese_reading(r,latin) if r else '')


PINYIN = ('líng yī èr sān sì wǔ liù qī bā jiǔ').split()
ZH_SYMBOLS=dict(zip('零一二三四五六七八九十百千',PINYIN+['shí','bǎi','qiān']))
ZH_TONES=dict(zip('零一二三四五六七八九十百千','ling2 yi1 er4 san1 si4 wu3 liu4 qi1 ba1 jiu3 shi2 bai3 qian1'.split()))


def korean_native(n, latin=False):
    if not 1<=n<=99: return None
    units=('zero hana dul set net daseot yeoseot ilgop yeodeol ahop' if latin else '영 하나 둘 셋 넷 다섯 여섯 일곱 여덟 아홉').split()
    tens=('zero yeol seumul seoreun maheun swin yesun ilheun yeodeun aheun' if latin else '영 열 스물 서른 마흔 쉰 예순 일흔 여든 아흔').split()
    q,r=divmod(n,10)
    return (tens[q] if q else '')+(units[r] if r else '')


def korean_sino(n, latin=False):
    units=('yeong il i sam sa o yuk chil pal gu' if latin else '영 일 이 삼 사 오 육 칠 팔 구').split()
    if n<10: return units[n]
    divisor,unit=next((d,u) for d,u in ((1000,'cheon' if latin else '천'),(100,'baek' if latin else '백'),(10,'sip' if latin else '십')) if n>=d)
    q,r=divmod(n,divisor)
    return ('' if q==1 else units[q])+unit+(korean_sino(r,latin) if r else '')


def filipino(n):
    units=('wala isa dalawa tatlo apat lima anim pito walo siyam sampu labing-isa labindalawa labintatlo labing-apat labinlima labing-anim labimpito labingwalo labinsiyam').split()
    if n<20: return units[n]
    if n<100:
        q,r=divmod(n,10); word='dalawampu tatlumpu apatnapu limampu animnapu pitumpu walumpu siyamnapu'.split()[q-2]
        return word+("'t "+units[r] if r else '')
    if n>=1000:
        q,r=divmod(n,1000); word=('isang' if q==1 else 'dalawang')+' libo'
    else:
        q,r=divmod(n,100); word='isang|dalawang|tatlong|apat na|limang|anim na|pitong|walong|siyam na'.split('|')[q-1]+' daan'
    return word+(' at '+filipino(r) if r else '')


def arabic_latin(n):
    units='sifr wahid ithnan thalatha arbaa khamsa sitta sabaa thamaniya tisaa ashara'.split()
    if n<=10: return units[n]
    if n==11: return 'ahada ashar'
    if n==12: return 'ithna ashar'
    if n<20: return units[n-10]+' ashar'
    if n<100:
        q,r=divmod(n,10)
        return (units[r]+' wa ' if r else '')+'ishrun thalathun arbaun khamsun sittun sabun thamanun tisun'.split()[q-2]
    if n>=1000:
        q,r=divmod(n,1000); prefix='alf' if q==1 else 'alfan'
    else:
        q,r=divmod(n,100); prefix='mia miatan thalathmia arbaamia khamsmia sittmia sabamia thamanmia tisamia'.split()[q-1]
    return prefix+(' wa '+arabic_latin(r) if r else '')


def slavic_latin(word,lang):
    letters=dict(zip('абвгдежзийклмнопрстуфхцчшщъыьэюяё', 'a b v g d e zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya yo'.split()))
    # Explicit mappings avoid zip truncation for silent signs and preserve distinctions.
    letters.update({'ъ':'','ь':'','ы':'y','э':'e','ю':'yu','я':'ya','ё':'yo','щ':'shch'})
    if lang=='uk': letters.update({'г':'h','ґ':'g','е':'e','є':'ye','и':'y','і':'i','ї':'yi','й':'y'})
    return ''.join(letters.get(c,c) for c in word)


def strip_latin_accents(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text) if not unicodedata.combining(c))


@lru_cache(maxsize=4)
def canonical_words(lang):
    if lang=='mr':
        return [south_asian(n,MR,'शे','हजार','शंभर').replace(' शे','शे') for n in range(WORD_LIMIT+1)]
    return zlib.decompress(base64.b64decode(DATA[lang])).decode('utf-8').split('\n')


LEGACY = {'en':english,'es':spanish,'fr':french,'de':german,'ar':arabic,'hi':hindi,'zh':cjk,'ja':lambda n:cjk(n,True)}
LEGACY_EXTRA={'zh':{'〇':0},'ja':{'〇':0,'ゼロ':0},'hi':{'सात':7,'पांच':5,'छः':6,'नौ':9},'ar':{'اثنين':2,'إثنان':2},'fr':{'deux cents':200}}


def legacy_variants(lang,n):
    if lang not in LEGACY or n>=1000: return
    word=LEGACY[lang](n); yield word
    if lang=='en' and n>=100 and n%100: yield word.replace(' hundred ',' hundred and ')
    if lang=='es': yield strip_latin_accents(word)
    if lang=='ar': yield word.replace('مئة','مائة').replace('مئتان','مائتان')


EN_FR_UNITS=("", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf")
EXTRA_VARIANTS={
    'de':{100:('hundert',),1000:('tausend',)},
    'ru':{1:('одна','одно'),1000:('тысяча',)},
    'uk':{1:('одна','одне'),1000:('тисяча',)},
    'he':{1:('אחד',),2:('שניים',),3:('שלושה',)},
    'el':{1:('ένας','μία','μια'),3:('τρεις',)},
    'ar':{3:('ثلاث',),2000:('ألفين','ألفان')},
    'nb':{21:('tjueen',)},
    'sv':{21:('tjugoen',)},
    'pt':{16:('dezasseis',),17:('dezassete',),19:('dezanove',)},
    'fr':{70:('septante',),80:('huitante',),90:('nonante',)},
    'es':{21:('veintiún','veintiun')},
}

# Common conversational collisions. These are accepted only when they are
# a legal next count; otherwise they are ignored/deleted like conversation.
# Short ASCII foreign words are protected conservatively, including newly
# generated romanizations. This is not an exhaustive English dictionary.
_CHAT_WORDS=frozenset('ok okay go to do on um try once teen hat net sex fire due cent chin char elf null pump opt pal pet bat bay dim bin gong sip tees seize bees hello lol yeah no yes'.split())
_ENGLISH_WORDS=frozenset(EN+['twenty','thirty','forty','fifty','sixty','seventy','eighty','ninety'])


def conversational_number_word(text):
    word=normalized_word(bare(text))
    return word in _CHAT_WORDS or (word.isascii() and word.isalpha() and len(word)<=4 and word not in _ENGLISH_WORDS)


def variants(lang,n,word):
    yield word
    yield from legacy_variants(lang,n)
    yield from EXTRA_VARIANTS.get(lang,{}).get(n,())
    if lang=='tr':
        # Turkish dotted/dotless I needs locale-specific casing aliases. Keep
        # the global normalization unchanged for other languages.
        upper=word.translate(str.maketrans({'i':'İ','ı':'I'})).upper()
        yield upper
        yield strip_latin_accents(word).replace('ı','i')
    if lang=='vi': yield word.replace('nghìn','ngàn')
    if lang=='pt':
        yield word.replace('dezesseis','dezasseis').replace('dezessete','dezassete').replace('dezenove','dezanove')
    if lang=='fr' and 70<=n<100:
        tens,unit=divmod(n,10)
        stem={7:'septante',8:'huitante',9:'nonante'}[tens]
        yield stem+(' et un' if unit==1 else ' '+EN_FR_UNITS[unit] if unit else '')
    if lang=='nb': yield word.replace('én','en')
    if lang=='sv' and n%10==1 and n>=20: yield word.removesuffix('ett')+'en' if word.endswith('ett') else word
    if lang=='ar' and 20<=n<=99: yield word.removesuffix('ون')+'ين' if word.endswith('ون') else word

    if lang in {'es','vi','fil'}:
        yield strip_latin_accents(word).replace('đ','d')
    if lang=='en' and n>=1000 and n%100:
        yield word.replace(' hundred ',' hundred and ')
        if n%1000<100: yield word.replace(' thousand ',' thousand and ')
    if lang=='fil':
        # Common modern Tagalog orthography in addition to ICU's marked spelling.
        yield filipino(n)
    if lang=='ja':
        kana=japanese_reading(n); yield kana
        yield ''.join(chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c for c in kana)
        if n==0: yield 'れい'; yield 'レイ'
        latin=japanese_reading(n,True); yield latin; yield latin.replace('uu','ū')
        if n==0: yield 'rei'
        # Common alternate final-digit readings (4, 7, 9).
        endings={4:('よん','し','yon','shi'),7:('なな','しち','nana','shichi'),9:('きゅう','く','kyuu','ku')}
        if n%10 in endings:
            old,new,old_l,new_l=endings[n%10]
            alternate=kana[:-len(old)]+new
            yield alternate; yield ''.join(chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c for c in alternate)
            alternate_l=latin[:-len(old_l)]+new_l
            yield alternate_l; yield alternate_l.replace('uu','ū')
    if lang=='zh':
        # ICU uses standard Hanzi; add common traditional/alternate and pinyin forms.
        standard=word.replace('〇','零')
        yield standard
        if all(c in ZH_SYMBOLS for c in standard):
            marked=' '.join(ZH_SYMBOLS[c] for c in standard)
            yield marked; yield strip_latin_accents(marked); yield ' '.join(ZH_TONES[c] for c in standard)
        if n==0: yield '〇'
        if n==2: yield '兩'; yield '两'
        if word.startswith('二百') or word.startswith('二千'):
            yield '兩'+word[1:]; yield '两'+word[1:]
            yield '兩'+standard[1:]; yield '两'+standard[1:]
    if lang=='ko':
        yield korean_sino(n); yield korean_sino(n,True)
        if n==0: yield '공'; yield 'gong'
        if 1<=n<=99:
            yield korean_native(n); yield korean_native(n,True)
            if n>=10 and n%10:
                for latin in (False,True):
                    yield korean_native(n//10*10,latin)+' '+korean_native(n%10,latin)
        if n==25: yield 'isibo'
        if n==21: yield 'isibil'
    if lang=='hi':
        yield word.replace('हज़ार','हजार')
        yield south_asian(n,HI_LATIN,'sau','hazaar')
        yield south_asian(n,HI_LATIN,'sau','hazar')
        for alias,number in {'pachis':25,'paccis':25,'paanch':5,'panch':5,'chaar':4,'cheh':6,'teen':3}.items():
            if n==number: yield alias
    if lang=='ar':
        yield word.replace('مئة','مائة').replace('مئتان','مائتان')
        # Strip only Arabic vowel marks, not characters such as hamza.
        if n>=1000:
            if n==2000: yield 'ألفان'
            if n<2000:
                tail=n-1000
                if tail: yield 'ألف و'+arabic(tail)
        if n==25: yield 'خمسة وعشرون'
        yield arabic_latin(n)
        if n==25: yield 'khamsa wa ishrun'; yield 'khamsa wa ishroon'
    if lang in {'ru','uk'}:
        yield slavic_latin(word,lang)
    if lang=='sr':
        yield serbian_cyrillic(word)
    if lang=='ur':
        yield south_asian(n,HI_LATIN,'sau','hazaar')
        yield south_asian(n,HI_LATIN,'sau','hazar')
        if n==6: yield 'چھے'
        if n==54: yield 'چون'
    if lang=='bn':
        yield word.replace(' শত','শো')
        if n==20: yield 'কুড়ি'
    if lang=='pa' and n==0: yield 'ਸਿਫਰ'
    if lang=='te':
        if n==100: yield 'నూరు'
        if n==200: yield 'ఇన్నూరు'
    if lang=='uz':
        yield word.replace('ʻ', "'")
    if lang=='ga':
        yield word.replace(',','')
    if lang=='mr':
        yield word.replace('शे',' शे').strip()
        if n==100: yield 'एकशे'; yield 'एक शे'
        if n==35: yield 'pastis'; yield 'pastees'
        if n==33: yield 'तेत्तीस'
        if n==37: yield 'सत्तातीस'
        if n==65: yield 'पंचासष्ट'
        if n==67: yield 'सत्तासष्ट'
        if n==73: yield 'त्रिहत्तर'
        if n==76: yield 'सहाहत्तर'
        if n==87: yield 'सत्याऐंशी'
        if n==97: yield 'सत्याण्णव'


def normalized_word(text):
    # Only Arabic vocalization is ignored; Indic vowel marks are meaningful.
    if text.isascii(): return ' '.join(text.lower().replace('-', ' ').split())
    text=unicodedata.normalize('NFC',text).casefold().translate(_WORD_TRANSLATION)
    return ' '.join(text.replace('-', ' ').split())


def entries(lang):
    for n,word in enumerate(canonical_words(lang)):
        for form in variants(lang,n,word):
            yield normalized_word(form),_WORD_VALUES[n]
    for form,n in LEGACY_EXTRA.get(lang,{}).items(): yield normalized_word(form),_WORD_VALUES[n]

# Preserve calculator syntax even when a number word has the same spelling.
MATH_RESERVED={'i','e','pi','sum','mod','int','log','sin','cos','tan','abs','sqrt','exp','ln','floor','ceil','factorial','binomial','integral','diff','prod','asin','acos','atan'}


@lru_cache(maxsize=1)
def _word_index():
    legacy={}
    for lang in LEGACY:
        for n in range(1000):
            for form in legacy_variants(lang,n): legacy[normalized_word(form)]=n
        for form,n in LEGACY_EXTRA.get(lang,{}).items(): legacy[normalized_word(form)]=n
    values=dict(legacy)
    # Keep a small conflict table; preserve V2 meanings for legacy words.
    alternatives={}
    for lang in LANGUAGES:
        for key,n in entries(lang):
            if key in alternatives:
                alternatives[key].add(n)
            elif key not in legacy and key in MATH_RESERVED:
                alternatives[key]={n}
            elif key not in values:
                values[key]=n
            elif values[key]!=n:
                alternatives[key]={values[key],n}
                if key not in legacy: del values[key]
    return values,{key:tuple(sorted(nums)) for key,nums in alternatives.items()}


def word_numbers():
    return _word_index()[0]


def classify_number_word(text):
    """One normalization/index probe; return (number, cross-language conflict)."""
    text=bare(text)
    if not text or len(text)>250: return None,False
    if text[0]=='\xad': text=text.lstrip('\xad')
    if not text or (not text[0].isalpha() and text[0]!='〇'): return None,False
    if ':' in text or ('-' in text and (text.endswith('-') or re.search(r'\s-|-\s|--',text))): return None,False
    key=normalized_word(text)
    values,alternatives=_word_index()
    n=values.get(key)
    return n,n is None and key not in MATH_RESERVED and key in alternatives


def ambiguous_number_word(text):
    return classify_number_word(text)[1]


def parse_number_word(text):
    return classify_number_word(text)[0]
