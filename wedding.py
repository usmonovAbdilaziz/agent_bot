"""Card invitations (wedding, birthday, sunnat): validation and image templates."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont, ImageOps
from designs import DESIGNS

ASSETS = Path(__file__).resolve().parent / 'wedding_assets'
UZ_TZ = timezone(timedelta(hours=5))
MONTHS = ('yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr')
WEEKDAYS = ('Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba')
FIELDS = ('groom', 'bride', 'date', 'time', 'address')
# Every kind has exactly five fields and is stored as invite type "wedding"; the kind
# lives in details["event"]. Older invitations have no key and stay weddings.
EVENTS = {
    'wedding': {'emoji': '💍', 'label': 'To‘y', 'fields': FIELDS,
                'short': ('Kuyov', 'Kelin', 'Sana', 'Vaqt', 'Manzil'),
                'ask': ('Kuyov ismini kiriting.', 'Kelin ismini kiriting.', 'To‘y sanasini kiriting. Masalan: 12.11.2027',
                        'To‘y vaqtini kiriting. Masalan: 17:00', 'To‘liq manzil va to‘yxona nomini kiriting.'),
                'sample': {'groom': 'Sardor', 'bride': 'Madina', 'address': 'Toshkent shahri, to‘yxona nomi'}},
    'birthday': {'emoji': '🎂', 'label': 'Tug‘ilgan kun', 'fields': ('name', 'age', 'date', 'time', 'address'),
                 'short': ('Ism', 'Yosh', 'Sana', 'Vaqt', 'Manzil'),
                 'ask': ('Tug‘ilgan kun egasining ismini kiriting.', 'Necha yoshga to‘ladi? Faqat son yozing. Masalan: 7',
                         'Bayram sanasini kiriting. Masalan: 12.11.2027', 'Boshlanish vaqtini kiriting. Masalan: 17:00',
                         'Bayram o‘tadigan manzilni kiriting.'),
                 'sample': {'name': 'Madina', 'age': '7', 'address': 'Toshkent shahri, kafe nomi'}},
    'sunnat': {'emoji': '🧢', 'label': 'Sunnat to‘yi', 'fields': ('name', 'host', 'date', 'time', 'address'),
               'short': ('Farzand ismi', 'Kim taklif qiladi', 'Sana', 'Vaqt', 'Manzil'),
               'ask': ('Farzand ismini kiriting. Bir nechta bo‘lsa: Ali va Vali', 'Kim taklif qiladi? Masalan: Karimovlar oilasi',
                       'To‘y sanasini kiriting. Masalan: 12.11.2027', 'To‘y vaqtini kiriting. Masalan: 12:00',
                       'To‘liq manzil yoki to‘yxona nomini kiriting.'),
               'sample': {'name': 'Muhammadali', 'host': 'Karimovlar oilasi', 'address': 'Toshkent shahri, to‘yxona nomi'}},
}


def event_of(raw):
    try: data = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError: return 'wedding'
    kind = data.get('event') if isinstance(data, dict) else None
    return kind if isinstance(kind, str) and kind in EVENTS else 'wedding'


def card_designs(kind):
    return [item for item in DESIGNS.values() if item['type'] == 'wedding' and item.get('event', 'wedding') == kind]


def card_design_ok(design, kind):
    return any(item['id'] == design for item in card_designs(kind))


def card_title(data):
    kind = event_of(data)
    if kind == 'wedding': title = f"{data.get('groom', '')} & {data.get('bride', '')}".strip(' &')
    else: title = f"{data.get('name', '')} — {'tug‘ilgan kun' if kind == 'birthday' else 'sunnat to‘yi'}"
    return title[:120]


def parse_date(value):
    return datetime.strptime(value, '%d.%m.%Y').date()


def validate_field(field, value):
    value = ' '.join(value.split())
    if field in ('groom', 'bride', 'name', 'host'):
        if not 1 <= len(value) <= 60: raise ValueError('Ism 1–60 belgidan iborat bo‘lsin.')
    elif field == 'age':
        if not (value.isascii() and value.isdigit() and len(value) <= 3 and 1 <= int(value) <= 120):
            raise ValueError('Yoshni 1 dan 120 gacha son bilan kiriting.')
        value = str(int(value))
    elif field == 'address':
        if not 1 <= len(value) <= 160: raise ValueError('Manzil 1–160 belgidan iborat bo‘lsin.')
    elif field == 'date':
        try: date = parse_date(value)
        except ValueError: raise ValueError('Sanani KK.OO.YYYY shaklida kiriting, masalan 12.11.2027.')
        if date < datetime.now(UZ_TZ).date(): raise ValueError('Kelajakdagi sanani kiriting.')
        value = date.strftime('%d.%m.%Y')
    elif field == 'time':
        try: value = datetime.strptime(value, '%H:%M').strftime('%H:%M')
        except ValueError: raise ValueError('Vaqtni SS:DD shaklida kiriting, masalan 17:00.')
    else:
        raise ValueError('Noma’lum maydon.')
    return value


def validated_details(raw):
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        result = {field: validate_field(field, data[field]) for field in EVENTS[event_of(data)]['fields'] if field != 'date'}
        result['date'] = parse_date(data['date']).strftime('%d.%m.%Y')
        if event_of(data) != 'wedding': result['event'] = event_of(data)
        return result
    except (ValueError, KeyError, TypeError):
        return None


def expires_at(data):
    date = parse_date(data['date'])
    return datetime(date.year, date.month, date.day, 23, 59, 59, tzinfo=UZ_TZ).timestamp()


@lru_cache(maxsize=4)
def _script_glyphs(name):
    font = ImageFont.truetype(str(ASSETS / name), 40)
    missing = bytes(font.getmask('\uffff'))
    return font, missing


@lru_cache(maxsize=512)
def has_glyph(char, name='MarckScript-Regular.ttf'):
    font, missing = _script_glyphs(name)
    return char.isspace() or bytes(font.getmask(char)) != missing


@lru_cache(maxsize=3)
def render_samples(kind='wedding'):
    """All designs of one kind side by side, shown before any question is asked."""
    sample = EVENTS[kind]['sample'] | {'event': kind, 'date': '17.04.2027', 'time': '18:00'}
    designs = [item['id'] for item in card_designs(kind)]
    sheet = Image.new('RGB', (380 * len(designs) + 20, 680), '#ffffff')
    for index, design in enumerate(designs):
        with Image.open(BytesIO(render_wedding(sample, design))) as card:
            sheet.paste(card.resize((360, 640), Image.Resampling.LANCZOS), (20 + index * 380, 20))
    output = BytesIO()
    sheet.save(output, 'JPEG', quality=88)
    return output.getvalue()


# Card look: artwork, display font, name colour, text colour, left/right text edges.
CARDS = {
    'birthday_balloons': ('birthday-balloons.png', 'BalsamiqSans-Bold.ttf', '#c8262b', '#1f2a63', (100, 620)),
    'birthday_night': ('birthday-night.png', 'BalsamiqSans-Bold.ttf', '#ffd257', '#ffffff', (90, 630)),
    'sunnat_doppi': ('sunnat-doppi.png', 'YesevaOne-Regular.ttf', '#0f6b43', '#15191c', (80, 640)),
    'sunnat_domes': ('sunnat-domes.png', 'YesevaOne-Regular.ttf', '#1b4f9c', '#16294d', (100, 620)),
}
# Vertical (top, bottom, font size) of: heading, name, line, date, time, address, host.
ROWS = {
    'birthday_balloons': ((180, 230, 32), (245, 375, 88), (385, 455, 48), (510, 565, 40), (570, 615, 28), (660, 800, 28), None),
    'birthday_night': ((195, 245, 30), (255, 375, 84), (380, 450, 46), (490, 545, 38), (550, 595, 28), (620, 750, 28), None),
    'sunnat_doppi': ((362, 412, 30), (420, 535, 72), (545, 620, 26), (650, 705, 38), (710, 755, 28), (780, 910, 28), (940, 1040, 26)),
    'sunnat_domes': ((150, 200, 30), (205, 320, 72), (330, 405, 26), (435, 490, 38), (495, 540, 28), (565, 690, 28), (715, 800, 26)),
}


def render_wedding(data, design='wedding_classic'):
    """Render the selected invitation with bounded, dynamically fitted text."""
    kind = event_of(data)
    if not card_design_ok(design, kind): design = card_designs(kind)[0]['id'] if kind != 'wedding' else 'wedding_classic'
    card = CARDS.get(design)
    floral = design == 'wedding_floral'
    anor = design == 'wedding_anor'
    artwork = card[0] if card else 'anor.png' if anor else 'ivory-floral.png' if floral else 'marble-gold.png'
    with Image.open(ASSETS / artwork) as source:
        image = ImageOps.fit(source.convert('RGB'), (720, 1280), method=Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image)
    regular, bold = ASSETS / 'DejaVuSans.ttf', ASSETS / 'DejaVuSans-Bold.ttf'
    serif = ASSETS / 'DejaVuSerif.ttf'
    ink, gold = '#252323', '#907257'

    def wrapped(text, font, width):
        lines = []
        current = ''
        for word in text.split():
            candidate = (current + ' ' + word).strip()
            if draw.textlength(candidate, font=font) <= width:
                current = candidate
                continue
            if current:
                lines.append(current)
                current = ''
            # A single long word still needs to fit within the card.
            for char in word:
                if current and draw.textlength(current + char, font=font) > width:
                    lines.append(current)
                    current = ''
                current += char
        if current:
            lines.append(current)
        return lines or ['']

    def text_box(text, box, size, *, strong=False, font_path=None, color=ink):
        left, top, right, bottom = box
        width, height = right - left, bottom - top
        path = font_path or (bold if strong else regular)
        for font_size in range(size, 8, -1):
            font = ImageFont.truetype(str(path), font_size)
            lines = wrapped(text, font, width)
            line_height = round(font_size * 1.3)
            if len(lines) * line_height <= height:
                break
        y = top + (height - len(lines) * line_height) / 2
        for line in lines:
            draw.text(((left + right) / 2, y), line, font=font, fill=color, anchor='mt')
            y += line_height

    date = parse_date(data['date'])
    month_year = f'{MONTHS[date.month - 1].capitalize()} {date.year}'
    if card:
        _, font_name, accent, text_color, (left, right) = card
        script = ASSETS / font_name
        name_font = script if all(has_glyph(char, font_name) for char in data['name']) else bold
        birthday = kind == 'birthday'
        host = '' if birthday else f'Hurmat bilan, {data["host"]}'
        host_font = script if all(has_glyph(char, font_name) for char in host) else serif
        # Name, heading, line and host may be split over lines; order follows ROWS.
        rows = (('Tug‘ilgan kunga taklif' if birthday else 'Sunnat to‘yi', script, text_color),
                (data['name'], name_font, accent),
                (f'{data["age"]} yosh' if birthday else 'Sizni sunnat to‘yimizga taklif etamiz', script if birthday else serif, text_color),
                (f'{date.day} {month_year}', bold, accent),
                (f'{WEEKDAYS[date.weekday()]}, {data["time"]}', regular, text_color),
                (data['address'], bold, text_color),
                (host, host_font, text_color))
        for (value, path, color), row in zip(rows, ROWS[design]):
            if row: text_box(value, (left, row[0], right, row[1]), row[2], font_path=path, color=color)
    elif anor:
        wine = '#8a1236'
        # Marck Script has no Қ/Ғ/Ҳ; both names switch together so they stay a pair.
        script = str(ASSETS / 'MarckScript-Regular.ttf')
        script = script if all(has_glyph(char) for char in data['groom'] + data['bride']) else serif
        text_box('To‘y taklifnomasi', (150, 185, 570, 230), 26, font_path=serif, color=wine)
        text_box(data['groom'], (120, 285, 600, 375), 76, font_path=script, color=wine)
        text_box('va', (300, 378, 420, 420), 28, font_path=serif, color=wine)
        text_box(data['bride'], (120, 422, 600, 512), 76, font_path=script, color=wine)
        text_box('Sizni nikoh to‘yimizga taklif etamiz', (140, 545, 580, 620), 25, font_path=serif)
        text_box(f'{date.day} {month_year}', (130, 655, 590, 710), 38, strong=True, color=wine)
        text_box(f'{WEEKDAYS[date.weekday()]}, {data["time"]}', (150, 715, 570, 760), 27)
        text_box(data['address'], (125, 800, 595, 950), 28, strong=True)
    elif floral:
        text_box('TO‘Y TAKLIFNOMASI', (120, 155, 600, 210), 25, font_path=serif, color=gold)
        text_box(data['groom'], (130, 463, 320, 540), 30, strong=True)
        text_box('&', (325, 466, 395, 538), 30, font_path=serif, color=gold)
        text_box(data['bride'], (400, 463, 590, 540), 30, strong=True)
        text_box('Sizni nikoh to‘yimizga taklif etamiz', (160, 570, 560, 642), 22, font_path=serif)
        text_box('SANA', (190, 680, 530, 706), 15, color=gold)
        text_box(f'{date.day} {month_year}', (180, 711, 540, 754), 28, strong=True)
        text_box(f'{WEEKDAYS[date.weekday()]}  ·  {data["time"]}', (180, 769, 540, 811), 22)
        text_box('MANZIL', (190, 850, 530, 875), 15, color=gold)
        text_box(data['address'], (164, 890, 556, 1040), 23, strong=True)
    else:
        text_box('TO‘Y TAKLIFNOMASI', (120, 170, 600, 220), 27, font_path=serif, color=gold)
        text_box(data['groom'], (140, 268, 580, 340), 42, strong=True)
        text_box('&', (300, 341, 420, 395), 34, font_path=serif, color=gold)
        text_box(data['bride'], (140, 396, 580, 468), 42, strong=True)
        text_box('Sizni hayotimizdagi eng baxtiyor kun — nikoh to‘yimizga taklif etamiz.',
                 (135, 505, 585, 610), 22, font_path=serif)
        draw.line((127, 662, 270, 662), fill=gold, width=2)
        draw.line((450, 662, 593, 662), fill=gold, width=2)
        text_box(data['time'], (130, 675, 265, 720), 23, strong=True)
        text_box(str(date.day), (285, 650, 435, 732), 48, strong=True)
        text_box(WEEKDAYS[date.weekday()], (450, 675, 590, 720), 21, strong=True)
        draw.line((127, 730, 270, 730), fill=gold, width=2)
        draw.line((450, 730, 593, 730), fill=gold, width=2)
        text_box(month_year, (215, 744, 505, 790), 26, strong=True)
        text_box('MANZIL', (108, 842, 382, 876), 16, color=gold)
        text_box(data['address'], (105, 880, 383, 1070), 23, strong=True)
    output = BytesIO()
    image.save(output, 'PNG', optimize=True)
    return output.getvalue()
