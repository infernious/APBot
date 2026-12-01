"""Offline cardinal word generators for selected non-ICU languages.
Indic unit vocabulary cross-checked against AI4Bharat/indic-numtowords (MIT,
see docs/counting-indic-license.txt). This module is not imported by APBot.
"""
UR='صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس بیس اکیس بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس اکتیس بتیس تینتیس چونتیس پینتیس چھتیس سینتیس اڑتیس انتالیس چالیس اکتالیس بیالیس تینتالیس چوالیس پینتالیس چھیالیس سینتالیس اڑتالیس انچاس پچاس اکیاون باون ترپن چوّن پچپن چھپن ستاون اٹھاون انسٹھ ساٹھ اکسٹھ باسٹھ ترسٹھ چونسٹھ پینسٹھ چھیاسٹھ سڑسٹھ اڑسٹھ انہتر ستر اکہتر بہتر تہتر چوہتر پچہتر چھہتر ستتر اٹھہتر اناسی اسی اکیاسی بیاسی تراسی چوراسی پچاسی چھیاسی ستاسی اٹھاسی نواسی نوے اکانوے بانوے ترانوے چورانوے پچانوے چھیانوے ستانوے اٹھانوے ننانوے'.split()
BN='শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোল সতেরো আঠারো ঊনিশ বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আটাশ ঊনত্রিশ ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ ঊনচল্লিশ চল্লিশ একচল্লিশ বিয়াল্লিশ তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ ঊনপঞ্চাশ পঞ্চাশ একান্ন বাহান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন ঊনষাট ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি ঊনসত্তর সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর ঊনআশি আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি আটাশি ঊননব্বই নব্বই একানব্বই বিরানব্বই তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই'.split()
GU='શૂન્ય એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ દસ અગિયાર બાર તેર ચૌદ પંદર સોળ સત્તર અઢાર ઓગણીસ વીસ એકવીસ બાવીસ તેવીસ ચોવીસ પચ્ચીસ છવ્વીસ સત્તાવીસ અઠ્ઠાવીસ ઓગણત્રીસ ત્રીસ એકત્રીસ બત્રીસ તેત્રીસ ચોત્રીસ પાંત્રીસ છત્રીસ સાડત્રીસ આડત્રીસ ઓગણચાલીસ ચાલીસ એકતાલીસ બેંતાલીસ તેતાલીસ ચુંમાલીસ પિસ્તાલીસ છેતાલીસ સુડતાલીસ અડતાલીસ ઓગણપચાસ પચાસ એકાવન બાવન ત્રેપન ચોપન પંચાવન છપ્પન સત્તાવન અઠ્ઠાવન ઓગણસાંઠ સાંઠ એકસઠ બાસઠ ત્રેસઠ ચોસઠ પાંસઠ છાસઠ સડસઠ અડસઠ ઓગણસિત્તેર સિત્તેર એકોતેર બોંતેર તોંતેર ચુમોતેર પંચોતેર છોંતેર સત્યોતેર અઠ્યોતેર ઓગણએંસી એંસી એક્યાસી બ્યાસી ત્યાસી ચોર્યાસી પંચ્યાસી છ્યાસી સત્યાસી અઠ્યાસી નેવ્યાસી નેવું એકાણું બાણું ત્રાણું ચોરાણું પંચાણું છન્નું સત્તાણું અઠ્ઠાણું નવ્વાણું'.split()
PA='ਸਿਫ਼ਰ ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ ਦਸ ਗਿਆਰਾਂ ਬਾਰਾਂ ਤੇਰਾਂ ਚੌਦਾਂ ਪੰਦਰਾਂ ਸੋਲਾਂ ਸਤਾਰਾਂ ਅਠਾਰਾਂ ਉੱਨੀ ਵੀਹ ਇੱਕੀ ਬਾਈ ਤੇਈ ਚੌਵੀ ਪੱਚੀ ਛੱਬੀ ਸਤਾਈ ਅਠਾਈ ਉੱਨਤੀ ਤੀਹ ਇੱਕਤੀ ਬੱਤੀ ਤੇਤੀ ਚੌਂਤੀ ਪੈਂਤੀ ਛੱਤੀ ਸੈਂਤੀ ਅਠੱਤੀ ਉਨਤਾਲੀ ਚਾਲੀ ਇਕਤਾਲੀ ਬਿਆਲੀ ਤਰਤਾਲੀ ਚੁਤਾਲੀ ਪੰਤਾਲੀ ਛਿਆਲੀ ਸੰਤਾਲੀ ਅਠਤਾਲੀ ਉਨੰਜਾ ਪੰਜਾਹ ਇਕਵੰਜਾ ਬਵੰਜਾ ਤਰਵੰਜਾ ਚਰਵੰਜਾ ਪਚਵੰਜਾ ਛਪੰਜਾ ਸਤਵੰਜਾ ਅਠਵੰਜਾ ਉਨਾਹਠ ਸੱਠ ਇਕਾਹਠ ਬਾਹਠ ਤਰੇਂਹਠ ਚੌਂਹਠ ਪੈਂਹਠ ਛਿਆਹਠ ਸਤਾਹਠ ਅਠਾਹਠ ਉਨੱਤਰ ਸੱਤਰ ਇਕਹੱਤਰ ਬਹੱਤਰ ਤਿਹੱਤਰ ਚੁਹੱਤਰ ਪਚੱਤਰ ਛਿਹੱਤਰ ਸਤੱਤਰ ਅਠੱਤਰ ਉਨਾਸੀ ਅੱਸੀ ਇਕਾਸੀ ਬਿਆਸੀ ਤਿਰਾਸੀ ਚੌਰਾਸੀ ਪਚਾਸੀ ਛਿਆਸੀ ਸਤਾਸੀ ਅਠਾਸੀ ਉਨੱਨਵੇਂ ਨੱਬੇ ਇਕਾਨਵੇਂ ਬਾਨਵੇਂ ਤਿਰਾਨਵੇਂ ਚੁਰਾਨਵੇਂ ਪਚਾਨਵੇਂ ਛਿਆਨਵੇਂ ਸਤਾਨਵੇਂ ਅਠਾਨਵੇਂ ਨੜਿਨਵੇਂ'.split()

def indic(n,u,h,t,one_h=None,one_t=None):
    if n<100:return u[n]
    q,r=divmod(n,1000 if n>=1000 else 100)
    prefix=(one_t if q==1 and one_t else u[q]+' '+t) if n>=1000 else (one_h if q==1 and one_h else u[q]+' '+h)
    return prefix+(' '+indic(r,u,h,t,one_h,one_t) if r else '')

def te(n):
    u='సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పందొమ్మిది'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,10); p='ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై'.split()[q-2]
    elif n<1000:
        q,r=divmod(n,100); p='వంద' if q==1 else u[q]+(' వందల' if r else ' వందలు')
        if q==1 and r:p='వంద'
    else:
        q,r=divmod(n,1000); p='వెయ్యి' if q==1 else 'రెండు వేలు'
    return p+(' '+te(r) if r else '')

def kn(n):
    u='ಸೊನ್ನೆ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು ಹನ್ನೊಂದು ಹನ್ನೆರಡು ಹದಿಮೂರು ಹದಿನಾಲ್ಕು ಹದಿನೈದು ಹದಿನಾರು ಹದಿನೇಳು ಹದಿನೆಂಟು ಹತ್ತೊಂಬತ್ತು'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,10); p='ಇಪ್ಪತ್ತು ಮೂವತ್ತು ನಲವತ್ತು ಐವತ್ತು ಅರವತ್ತು ಎಪ್ಪತ್ತು ಎಂಬತ್ತು ತೊಂಬತ್ತು'.split()[q-2]
        return p if not r else p[:-1]+'ೊಂದು ೆರಡು ್ತ್ಮೂರು ್ತ್ನಾಲ್ಕು ೈದು ಾರು ೇಳು ೆಂಟು ೊಂಬತ್ತು'.split()[r-1] if r not in (3,4) else p[:-1]+('್ತ್ಮೂರು' if r==3 else '್ತ್ನಾಲ್ಕು')
    if n<1000:
        q,r=divmod(n,100); p='ನೂರು ಇನ್ನೂರು ಮುನ್ನೂರು ನಾನ್ನೂರು ಐನೂರು ಆರುನೂರು ಏಳುನೂರು ಎಂಟುನೂರು ಒಂಬೈನೂರು'.split()[q-1]
        if not r:return p
        return p[:-1]+' '+kn(r) if r>=10 else p[:-1]+'ೊಂದು ೆರಡು ್ಮೂರು ್ನಾಲ್ಕು ೈದು ಾರು ೇಳು ೆಂಟು ೊಂಬತ್ತು'.split()[r-1]
    q,r=divmod(n,1000); p='ಸಾವಿರ' if q==1 else 'ಎರಡು ಸಾವಿರ'
    return p+('ದ '+kn(r) if r else '')

def ml(n):
    u='പൂജ്യം ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് പതിനൊന്ന് പന്ത്രണ്ട് പതിമൂന്ന് പതിനാല് പതിനഞ്ച് പതിനാറ് പതിനേഴ് പതിനെട്ട് പത്തൊമ്പത്'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,10); p='ഇരുപത് മുപ്പത് നാല്പത് അമ്പത് അറുപത് എഴുപത് എൺപത് തൊണ്ണൂറ്'.split()[q-2]
        if not r:return p
        stem='തൊണ്ണൂറ്റി' if q==9 else p[:-2]+'ത്തി'
        return stem+' '+u[r]
    if n<1000:
        q,r=divmod(n,100); p='നൂറ് ഇരുനൂറ് മുന്നൂറ് നാനൂറ് അഞ്ഞൂറ് അറുനൂറ് എഴുനൂറ് എണ്ണൂറ് തൊള്ളായിരം'.split()[q-1]
        if not r:return p
        return (p[:-2]+'റ്റി' if q!=9 else 'തൊള്ളായിരത്തി')+' '+ml(r)
    q,r=divmod(n,1000); p='ആയിരം' if q==1 else 'രണ്ടായിരം'
    return p if not r else p[:-1]+'ത്തി '+ml(r)

def decimal_words(n,units,tens,hundreds,thousand,join=' '):
    if n<10:return units[n]
    if n<100:q,r=divmod(n,10); p=tens[q-1]
    elif n<1000:q,r=divmod(n,100); p=hundreds[q-1]
    else:q,r=divmod(n,1000); p=thousand[q-1]
    return p+(join+decimal_words(r,units,tens,hundreds,thousand,join) if r else '')

def uz(n):
    u='nol bir ikki uch toʻrt besh olti yetti sakkiz toʻqqiz'.split()
    return decimal_words(n,u,'oʻn yigirma oʻttiz qirq ellik oltmish yetmish sakson toʻqson'.split(),['yuz']+[x+' yuz' for x in u[2:]],['ming','ikki ming'])

def mn(n):
    u='тэг нэг хоёр гурав дөрөв тав зургаа долоо найм ес'.split()
    if n<10:return u[n]
    if n<100:
        q,r=divmod(n,10); p=('арав хорь гуч дөч тавь жар дал ная ер' if not r else 'арван хорин гучин дөчин тавин жаран далан наян ерэн').split()[q-1]
    elif n<1000:
        q,r=divmod(n,100); p='нэг хоёр гурван дөрвөн таван зургаан долоон найман есөн'.split()[q-1]+(' зуун' if r else ' зуу')
    else:
        q,r=divmod(n,1000);p=('нэг' if q==1 else 'хоёр')+(' мянган' if r else ' мянга')
    return p+(' '+mn(r) if r else '')

def gl(n):
    u='cero un dous tres catro cinco seis sete oito nove dez once doce trece catorce quince dezaseis dezasete dezaoito dezanove'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,10); p='vinte trinta corenta cincuenta sesenta setenta oitenta noventa'.split()[q-2]; sep=' e '
    elif n<1000:
        q,r=divmod(n,100); p='cento douscentos trescentos catrocentos cincocentos seiscentos setecentos oitocentos novecentos'.split()[q-1];sep=' '
        if n==100:return 'cen'
    else:q,r=divmod(n,1000);p='mil' if q==1 else 'dous mil';sep=' '
    return p+(sep+gl(r) if r else '')

def eu(n):
    u='zero bat bi hiru lau bost sei zazpi zortzi bederatzi hamar hamaika hamabi hamahiru hamalau hamabost hamasei hamazazpi hemezortzi hemeretzi'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,20); p='hogei berrogei hirurogei laurogei'.split()[q-1];sep='ta '
    elif n<1000:
        q,r=divmod(n,100);p='ehun berrehun hirurehun laurehun bostehun seiehun zazpiehun zortziehun bederatziehun'.split()[q-1];sep=' eta '
    else:q,r=divmod(n,1000);p='mila' if q==1 else 'bi mila';sep=' eta ' if r<100 else ' '
    return p+(sep+eu(r) if r else '')

def sl(n):
    u='nič ena dva tri štiri pet šest sedem osem devet deset enajst dvanajst trinajst štirinajst petnajst šestnajst sedemnajst osemnajst devetnajst'.split()
    if n<20:return u[n]
    if n<100:
        q,r=divmod(n,10);p='dvajset trideset štirideset petdeset šestdeset sedemdeset osemdeset devetdeset'.split()[q-2]
        return (('en' if r==1 else u[r])+'in' if r else '')+p
    if n<1000:q,r=divmod(n,100);p='sto dvesto tristo štiristo petsto šeststo sedemsto osemsto devetsto'.split()[q-1]
    else:q,r=divmod(n,1000);p='tisoč' if q==1 else 'dva tisoč'
    return p+(' '+sl(r) if r else '')

RULES={'ur':lambda n:indic(n,UR,'سو','ہزار','سو','ایک ہزار'), 'bn':lambda n:indic(n,BN,'শত','হাজার','একশো','এক হাজার'), 'gu':lambda n:indic(n,GU,'સો','હજાર','સો','એક હજાર'), 'pa':lambda n:indic(n,PA,'ਸੌ','ਹਜ਼ਾਰ','ਸੌ','ਇੱਕ ਹਜ਼ਾਰ'), 'te':te,'kn':kn,'ml':ml,'uz':uz,'mn':mn,'gl':gl,'eu':eu,'sl':sl}

def south_slavic(n,lang):
    if lang=='mk':
        u='нула еден два три четири пет шест седум осум девет десет единаесет дванаесет тринаесет четиринаесет петнаесет шеснаесет седумнаесет осумнаесет деветнаесет'.split()
        tens='дваесет триесет четириесет педесет шеесет седумдесет осумдесет деведесет'.split()
        hundreds='сто двесте триста четиристотини петстотини шестстотини седумстотини осумстотини деветстотини'.split();thousand=['илјада','две илјади'];con=' и '
    else:
        u='nula jedan dva tri četiri pet šest sedam osam devet deset jedanaest dvanaest trinaest četrnaest petnaest šesnaest sedamnaest osamnaest devetnaest'.split()
        tens='dvadeset trideset četrdeset pedeset šezdeset sedamdeset osamdeset devedeset'.split()
        hundreds=('sto dvesta trista četiristo petsto šeststo sedamsto osamsto devetsto' if lang=='sr' else 'sto dvjesto tristo četiristo petsto šeststo sedamsto osamsto devetsto').split();thousand=['hiljada','dve hiljade' if lang=='sr' else 'dvije hiljade'];con=' '
    if n<20: result=u[n]
    elif n<100:
        q,r=divmod(n,10);result=tens[q-2]+(con+u[r] if r else '')
    elif n<1000:
        q,r=divmod(n,100);result=hundreds[q-1]+((' и ' if lang=='mk' and r<10 else ' ')+south_slavic(r,lang) if r else '')
    else:
        q,r=divmod(n,1000);result=thousand[q-1]+(' '+south_slavic(r,lang) if r else '')
    return result

RULES.update({'sr':lambda n:south_slavic(n,'sr'),'bs':lambda n:south_slavic(n,'bs'),'mk':lambda n:south_slavic(n,'mk')})
